use std::{
    net::{IpAddr, Ipv4Addr, Ipv6Addr, SocketAddr},
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    time::{Duration, Instant},
};

use hickory_proto::{
    op::{DEFAULT_MAX_PAYLOAD_LEN, Edns, Message, MessageType, OpCode, Query, ResponseCode},
    rr::{
        DNSClass, Name, RData, Record, RecordType,
        rdata::{A, AAAA},
    },
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream, UdpSocket},
    time::timeout,
};
use tracing::{debug, info, warn};

use crate::{
    cache::{CacheKey, DnsCache},
    config::Config,
    domain::{domain_matches, names_equal, normalize_name},
};

const TCP_IDLE_TIMEOUT: Duration = Duration::from_secs(10);
const MAX_DNS_WIRE_SIZE: usize = u16::MAX as usize;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Transport {
    Udp,
    Tcp,
}

pub struct DnsService {
    config: Arc<Config>,
    cache: DnsCache,
    next_upstream: AtomicUsize,
}

enum StaticLookup {
    NotMatched,
    Found(Vec<Record>),
}

impl DnsService {
    pub fn new(config: Arc<Config>) -> Self {
        let cache = DnsCache::new(config.cache_size);
        Self {
            config,
            cache,
            next_upstream: AtomicUsize::new(0),
        }
    }

    pub fn config(&self) -> &Config {
        &self.config
    }

    pub async fn handle_packet(&self, packet: &[u8], transport: Transport) -> Option<Vec<u8>> {
        let request = match Message::from_vec(packet) {
            Ok(message) => message,
            Err(error) => {
                debug!(%error, "dropping malformed DNS packet");
                return None;
            }
        };

        if request.metadata.message_type != MessageType::Query {
            debug!("dropping DNS message that is not a query");
            return None;
        }

        let response = self.handle_message(request, transport).await;
        match response.to_vec() {
            Ok(bytes) => Some(bytes),
            Err(error) => {
                warn!(%error, "failed to encode DNS response");
                None
            }
        }
    }

    pub async fn handle_message(&self, request: Message, transport: Transport) -> Message {
        let started = Instant::now();

        if request.metadata.op_code != OpCode::Query {
            return response_from_request(&request, ResponseCode::NotImp);
        }

        if request.queries.len() != 1 {
            return response_from_request(&request, ResponseCode::FormErr);
        }

        let query = &request.queries[0];
        let qname = normalize_name(&query.name().to_ascii());

        if self.config.log_queries {
            info!(
                qname = %qname,
                qtype = ?query.query_type(),
                transport = ?transport,
                "dns query"
            );
        }

        if let StaticLookup::Found(records) = self.static_lookup(query, &qname) {
            let mut response = response_from_request(&request, ResponseCode::NoError);
            response.answers = records;
            debug!(
                qname = %qname,
                answers = response.answers.len(),
                elapsed_ms = started.elapsed().as_millis(),
                "answered from local rules"
            );
            return response;
        }

        let cache_key = CacheKey::from_request(&request);
        if let Some(key) = &cache_key {
            if let Some(response) = self.cache.get(key, &request) {
                debug!(
                    qname = %qname,
                    elapsed_ms = started.elapsed().as_millis(),
                    "answered from cache"
                );
                return response;
            }
        }

        let candidates = self.upstream_candidates(&qname);
        if candidates.is_empty() {
            warn!(qname = %qname, "no upstream server configured for non-local query");
            return response_from_request(&request, ResponseCode::ServFail);
        }

        if let Some(response) = self.forward(&request, &candidates, transport).await {
            if let Some(key) = cache_key {
                self.cache.insert(key, response.clone());
            }
            debug!(
                qname = %qname,
                elapsed_ms = started.elapsed().as_millis(),
                "answered from upstream"
            );
            return response;
        }

        warn!(qname = %qname, "all upstream servers failed");
        response_from_request(&request, ResponseCode::ServFail)
    }

    fn static_lookup(&self, query: &Query, qname: &str) -> StaticLookup {
        if query.query_class() != DNSClass::IN {
            return StaticLookup::NotMatched;
        }

        let qtype = query.query_type();

        let host_matches: Vec<_> = self
            .config
            .host_records
            .iter()
            .filter(|record| record.names.iter().any(|name| name == qname))
            .collect();
        if !host_matches.is_empty() {
            let mut answers = Vec::new();
            for host in host_matches {
                let ttl = host.ttl.unwrap_or(self.config.local_ttl);
                for ip in &host.ips {
                    if let Some(record) = record_for_ip(query.name(), *ip, qtype, ttl) {
                        answers.push(record);
                    }
                }
            }
            return StaticLookup::Found(answers);
        }

        let best_matches: Vec<(usize, &crate::config::AddressRule)> = self
            .config
            .address_rules
            .iter()
            .filter_map(|rule| {
                let best_length = rule
                    .domains
                    .iter()
                    .filter(|domain| domain_matches(qname, domain))
                    .map(String::len)
                    .max()?;
                Some((best_length, rule))
            })
            .collect();

        let Some(longest_match) = best_matches.iter().map(|(length, _)| *length).max() else {
            return StaticLookup::NotMatched;
        };

        let mut answers = Vec::new();
        for (_, rule) in best_matches
            .into_iter()
            .filter(|(length, _)| *length == longest_match)
        {
            for ip in &rule.ips {
                if let Some(record) = record_for_ip(query.name(), *ip, qtype, self.config.local_ttl)
                {
                    answers.push(record);
                }
            }
        }
        StaticLookup::Found(answers)
    }

    fn upstream_candidates(&self, qname: &str) -> Vec<SocketAddr> {
        let mut best_length: Option<usize> = None;
        let mut selected = Vec::new();

        for entry in &self.config.domain_upstreams {
            if !domain_matches(qname, &entry.domain) {
                continue;
            }
            let length = entry.domain.len();
            match best_length {
                None => {
                    best_length = Some(length);
                    selected.clone_from(&entry.upstreams);
                }
                Some(current) if length > current => {
                    best_length = Some(length);
                    selected.clone_from(&entry.upstreams);
                }
                Some(current) if length == current => {
                    for upstream in &entry.upstreams {
                        if !selected.contains(upstream) {
                            selected.push(*upstream);
                        }
                    }
                }
                Some(_) => {}
            }
        }

        if selected.is_empty() {
            selected.clone_from(&self.config.default_upstreams);
        }

        if selected.len() > 1 {
            let offset = self.next_upstream.fetch_add(1, Ordering::Relaxed) % selected.len();
            selected.rotate_left(offset);
        }

        selected
    }

    async fn forward(
        &self,
        request: &Message,
        candidates: &[SocketAddr],
        transport: Transport,
    ) -> Option<Message> {
        let mut upstream_query = request.clone();
        upstream_query.metadata.message_type = MessageType::Query;
        upstream_query.metadata.recursion_desired = true;
        let wire = match upstream_query.to_vec() {
            Ok(wire) => wire,
            Err(error) => {
                warn!(%error, "failed to encode upstream DNS query");
                return None;
            }
        };

        let exchange_timeout = Duration::from_millis(self.config.upstream_timeout_ms);

        for upstream in candidates {
            let result = match transport {
                Transport::Udp => exchange_udp(*upstream, &wire, exchange_timeout).await,
                Transport::Tcp => exchange_tcp(*upstream, &wire, exchange_timeout).await,
            };

            match result {
                Ok(mut response) if response_matches_query(&upstream_query, &response) => {
                    response.metadata.id = request.metadata.id;
                    response.metadata.recursion_desired = request.metadata.recursion_desired;
                    response.metadata.checking_disabled = request.metadata.checking_disabled;
                    response.metadata.recursion_available = true;
                    return Some(response);
                }
                Ok(_) => {
                    debug!(%upstream, "ignoring mismatched upstream DNS response");
                }
                Err(error) => {
                    debug!(%upstream, %error, "upstream DNS exchange failed");
                }
            }
        }

        None
    }
}

fn response_from_request(request: &Message, response_code: ResponseCode) -> Message {
    let mut response = Message::new(
        request.metadata.id,
        MessageType::Response,
        request.metadata.op_code,
    );
    response.metadata.recursion_desired = request.metadata.recursion_desired;
    response.metadata.recursion_available = true;
    response.metadata.checking_disabled = request.metadata.checking_disabled;
    response.metadata.response_code = response_code;
    response.queries = request.queries.clone();

    if let Some(request_edns) = &request.edns {
        let mut response_edns = Edns::new();
        response_edns.set_max_payload(DEFAULT_MAX_PAYLOAD_LEN);
        response_edns.set_dnssec_ok(request_edns.flags().dnssec_ok);
        response.edns = Some(response_edns);
    }

    response
}

fn record_for_ip(owner: &Name, ip: IpAddr, qtype: RecordType, ttl: u32) -> Option<Record> {
    match ip {
        IpAddr::V4(address) if matches!(qtype, RecordType::A | RecordType::ANY) => Some(
            Record::from_rdata(owner.clone(), ttl, RData::A(A::from(address))),
        ),
        IpAddr::V6(address) if matches!(qtype, RecordType::AAAA | RecordType::ANY) => Some(
            Record::from_rdata(owner.clone(), ttl, RData::AAAA(AAAA::from(address))),
        ),
        _ => None,
    }
}

fn response_matches_query(query: &Message, response: &Message) -> bool {
    if response.metadata.message_type != MessageType::Response
        || response.metadata.id != query.metadata.id
        || response.queries.len() != query.queries.len()
    {
        return false;
    }

    query
        .queries
        .iter()
        .zip(&response.queries)
        .all(|(expected, actual)| {
            names_equal(expected.name(), actual.name())
                && expected.query_type() == actual.query_type()
                && expected.query_class() == actual.query_class()
        })
}

async fn exchange_udp(
    upstream: SocketAddr,
    request_wire: &[u8],
    exchange_timeout: Duration,
) -> Result<Message, String> {
    let bind_addr = match upstream {
        SocketAddr::V4(_) => SocketAddr::new(IpAddr::V4(Ipv4Addr::UNSPECIFIED), 0),
        SocketAddr::V6(_) => SocketAddr::new(IpAddr::V6(Ipv6Addr::UNSPECIFIED), 0),
    };
    let socket = UdpSocket::bind(bind_addr)
        .await
        .map_err(|error| format!("failed to bind UDP socket: {error}"))?;
    socket
        .connect(upstream)
        .await
        .map_err(|error| format!("failed to connect UDP socket: {error}"))?;
    socket
        .send(request_wire)
        .await
        .map_err(|error| format!("failed to send UDP query: {error}"))?;

    let mut buffer = vec![0_u8; MAX_DNS_WIRE_SIZE];
    let len = timeout(exchange_timeout, socket.recv(&mut buffer))
        .await
        .map_err(|_| "UDP response timed out".to_owned())?
        .map_err(|error| format!("failed to receive UDP response: {error}"))?;

    Message::from_vec(&buffer[..len])
        .map_err(|error| format!("invalid upstream DNS response: {error}"))
}

async fn exchange_tcp(
    upstream: SocketAddr,
    request_wire: &[u8],
    exchange_timeout: Duration,
) -> Result<Message, String> {
    let request_len = u16::try_from(request_wire.len())
        .map_err(|_| "upstream DNS query is too large for TCP framing".to_owned())?;

    let response_wire = timeout(exchange_timeout, async {
        let mut stream = TcpStream::connect(upstream).await?;
        stream.write_all(&request_len.to_be_bytes()).await?;
        stream.write_all(request_wire).await?;
        stream.flush().await?;

        let mut length_bytes = [0_u8; 2];
        stream.read_exact(&mut length_bytes).await?;
        let response_len = usize::from(u16::from_be_bytes(length_bytes));
        let mut buffer = vec![0_u8; response_len];
        stream.read_exact(&mut buffer).await?;
        Ok::<Vec<u8>, std::io::Error>(buffer)
    })
    .await
    .map_err(|_| "TCP upstream response timed out".to_owned())?
    .map_err(|error| format!("TCP upstream exchange failed: {error}"))?;

    Message::from_vec(&response_wire)
        .map_err(|error| format!("invalid upstream DNS response: {error}"))
}

pub async fn serve_udp(socket: Arc<UdpSocket>, service: Arc<DnsService>) -> std::io::Result<()> {
    let mut buffer = vec![0_u8; 4096];

    loop {
        let (len, peer) = socket.recv_from(&mut buffer).await?;
        if len == 0 {
            continue;
        }

        let packet = buffer[..len].to_vec();
        let socket = Arc::clone(&socket);
        let service = Arc::clone(&service);
        tokio::spawn(async move {
            if let Some(response) = service.handle_packet(&packet, Transport::Udp).await {
                if let Err(error) = socket.send_to(&response, peer).await {
                    debug!(%error, %peer, "failed to send UDP DNS response");
                }
            }
        });
    }
}

pub async fn serve_tcp(listener: TcpListener, service: Arc<DnsService>) -> std::io::Result<()> {
    loop {
        let (stream, peer) = listener.accept().await?;
        let service = Arc::clone(&service);
        tokio::spawn(async move {
            if let Err(error) = handle_tcp_connection(stream, service).await {
                debug!(%error, %peer, "TCP DNS connection closed with error");
            }
        });
    }
}

async fn handle_tcp_connection(
    mut stream: TcpStream,
    service: Arc<DnsService>,
) -> std::io::Result<()> {
    loop {
        let mut length_bytes = [0_u8; 2];
        match timeout(TCP_IDLE_TIMEOUT, stream.read_exact(&mut length_bytes)).await {
            Ok(Ok(_)) => {}
            Ok(Err(error)) if error.kind() == std::io::ErrorKind::UnexpectedEof => return Ok(()),
            Ok(Err(error)) => return Err(error),
            Err(_) => return Ok(()),
        }

        let request_len = usize::from(u16::from_be_bytes(length_bytes));
        if request_len == 0 {
            return Ok(());
        }

        let mut request = vec![0_u8; request_len];
        timeout(TCP_IDLE_TIMEOUT, stream.read_exact(&mut request))
            .await
            .map_err(|_| {
                std::io::Error::new(std::io::ErrorKind::TimedOut, "TCP DNS read timed out")
            })??;

        let Some(response) = service.handle_packet(&request, Transport::Tcp).await else {
            return Ok(());
        };
        let response_len = u16::try_from(response.len()).map_err(|_| {
            std::io::Error::new(
                std::io::ErrorKind::InvalidData,
                "DNS response is too large for TCP framing",
            )
        })?;

        stream.write_all(&response_len.to_be_bytes()).await?;
        stream.write_all(&response).await?;
        stream.flush().await?;
    }
}
