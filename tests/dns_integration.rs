use std::{
    net::{Ipv4Addr, SocketAddr},
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    time::Duration,
};

use hickory_proto::{
    op::{Edns, Message, MessageType, Query, ResponseCode},
    rr::{Name, RData, Record, RecordType, rdata::A},
};
use masq_rs::{Config, DnsService, serve_tcp, serve_udp};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream, UdpSocket},
    task::JoinHandle,
    time::timeout,
};

struct MockUpstream {
    addr: SocketAddr,
    hits: Arc<AtomicUsize>,
    handle: JoinHandle<()>,
}

impl Drop for MockUpstream {
    fn drop(&mut self) {
        self.handle.abort();
    }
}

async fn spawn_mock_upstream(ip: Ipv4Addr, ttl: u32) -> MockUpstream {
    let socket = UdpSocket::bind("127.0.0.1:0").await.unwrap();
    let addr = socket.local_addr().unwrap();
    let hits = Arc::new(AtomicUsize::new(0));
    let hits_for_task = Arc::clone(&hits);

    let handle = tokio::spawn(async move {
        let mut buffer = vec![0_u8; 4096];
        loop {
            let (len, peer) = socket.recv_from(&mut buffer).await.unwrap();
            hits_for_task.fetch_add(1, Ordering::SeqCst);
            let request = Message::from_vec(&buffer[..len]).unwrap();
            let mut response = Message::new(
                request.metadata.id,
                MessageType::Response,
                request.metadata.op_code,
            );
            response.metadata.recursion_desired = request.metadata.recursion_desired;
            response.metadata.recursion_available = true;
            response.queries = request.queries.clone();
            if let Some(query) = request.queries.first() {
                response.add_answer(Record::from_rdata(
                    query.name().clone(),
                    ttl,
                    RData::A(A::from(ip)),
                ));
            }
            let wire = response.to_vec().unwrap();
            socket.send_to(&wire, peer).await.unwrap();
        }
    });

    MockUpstream { addr, hits, handle }
}

async fn spawn_udp_proxy(config: Config) -> (SocketAddr, JoinHandle<std::io::Result<()>>) {
    let socket = Arc::new(UdpSocket::bind("127.0.0.1:0").await.unwrap());
    let addr = socket.local_addr().unwrap();
    let service = Arc::new(DnsService::new(Arc::new(config)));
    let handle = tokio::spawn(serve_udp(socket, service));
    (addr, handle)
}

fn query_message(name: &str, record_type: RecordType) -> Message {
    let mut request = Message::query();
    request.add_query(Query::query(Name::from_ascii(name).unwrap(), record_type));
    request
}

async fn send_udp_query(server: SocketAddr, request: &Message) -> Message {
    let socket = UdpSocket::bind("127.0.0.1:0").await.unwrap();
    let wire = request.to_vec().unwrap();
    socket.send_to(&wire, server).await.unwrap();
    let mut buffer = vec![0_u8; 4096];
    let len = timeout(Duration::from_secs(2), socket.recv(&mut buffer))
        .await
        .expect("timed out waiting for DNS response")
        .unwrap();
    Message::from_vec(&buffer[..len]).unwrap()
}

fn answer_ip(response: &Message) -> String {
    let record = response
        .answers
        .first()
        .expect("response should contain an answer");
    match &record.data {
        RData::A(address) => address.to_string(),
        other => panic!("expected A record, got {other:?}"),
    }
}

#[tokio::test]
async fn static_rules_override_upstream_and_echo_edns() {
    let upstream = spawn_mock_upstream(Ipv4Addr::new(203, 0, 113, 1), 60).await;
    let config_text = format!(
        "server={}#{}\naddress=/example.test/192.0.2.10\nhost-record=router.lan,192.168.1.1,120\nlocal-ttl=42\ncache-size=16\n",
        upstream.addr.ip(),
        upstream.addr.port()
    );
    let config = Config::parse_str(&config_text).unwrap().config;
    let (server, server_handle) = spawn_udp_proxy(config).await;

    let mut request = query_message("www.example.test.", RecordType::A);
    request.set_edns(Edns::new());
    let response = send_udp_query(server, &request).await;
    assert_eq!(response.metadata.response_code, ResponseCode::NoError);
    assert_eq!(response.metadata.id, request.metadata.id);
    assert_eq!(answer_ip(&response), "192.0.2.10");
    assert_eq!(response.answers[0].ttl, 42);
    assert!(response.edns.is_some());

    let request = query_message("router.lan.", RecordType::A);
    let response = send_udp_query(server, &request).await;
    assert_eq!(answer_ip(&response), "192.168.1.1");
    assert_eq!(response.answers[0].ttl, 120);

    let request = query_message("www.example.test.", RecordType::AAAA);
    let response = send_udp_query(server, &request).await;
    assert_eq!(response.metadata.response_code, ResponseCode::NoError);
    assert!(response.answers.is_empty());
    assert_eq!(upstream.hits.load(Ordering::SeqCst), 0);

    server_handle.abort();
}

#[tokio::test]
async fn forwards_once_then_returns_cached_answer() {
    let upstream = spawn_mock_upstream(Ipv4Addr::new(203, 0, 113, 7), 60).await;
    let config_text = format!(
        "server={}#{}\ncache-size=16\nlocal-ttl=60\n",
        upstream.addr.ip(),
        upstream.addr.port()
    );
    let config = Config::parse_str(&config_text).unwrap().config;
    let (server, server_handle) = spawn_udp_proxy(config).await;

    let first_request = query_message("cache.example.test.", RecordType::A);
    let first = send_udp_query(server, &first_request).await;
    assert_eq!(first.metadata.id, first_request.metadata.id);
    assert_eq!(answer_ip(&first), "203.0.113.7");
    assert_eq!(first.answers[0].ttl, 60);

    let second_request = query_message("CACHE.EXAMPLE.TEST.", RecordType::A);
    let second = send_udp_query(server, &second_request).await;
    assert_eq!(second.metadata.id, second_request.metadata.id);
    assert_eq!(answer_ip(&second), "203.0.113.7");
    assert!(second.answers[0].ttl <= 60);
    assert!(second.answers[0].ttl > 0);
    assert_eq!(upstream.hits.load(Ordering::SeqCst), 1);

    server_handle.abort();
}

#[tokio::test]
async fn routes_domain_specific_queries_to_selected_upstream() {
    let corp_upstream = spawn_mock_upstream(Ipv4Addr::new(192, 0, 2, 1), 30).await;
    let default_upstream = spawn_mock_upstream(Ipv4Addr::new(198, 51, 100, 2), 30).await;
    let config_text = format!(
        "server={}#{}\nserver=/corp.test/{}#{}\ncache-size=0\n",
        default_upstream.addr.ip(),
        default_upstream.addr.port(),
        corp_upstream.addr.ip(),
        corp_upstream.addr.port()
    );
    let config = Config::parse_str(&config_text).unwrap().config;
    let (server, server_handle) = spawn_udp_proxy(config).await;

    let request = query_message("app.corp.test.", RecordType::A);
    let response = send_udp_query(server, &request).await;
    assert_eq!(answer_ip(&response), "192.0.2.1");
    assert_eq!(corp_upstream.hits.load(Ordering::SeqCst), 1);
    assert_eq!(default_upstream.hits.load(Ordering::SeqCst), 0);

    let request = query_message("public.test.", RecordType::A);
    let response = send_udp_query(server, &request).await;
    assert_eq!(answer_ip(&response), "198.51.100.2");
    assert_eq!(corp_upstream.hits.load(Ordering::SeqCst), 1);
    assert_eq!(default_upstream.hits.load(Ordering::SeqCst), 1);

    server_handle.abort();
}

#[tokio::test]
async fn serves_dns_over_tcp_with_length_prefix() {
    let config = Config::parse_str("address=/tcp.test/203.0.113.9\nlocal-ttl=30\ncache-size=0\n")
        .unwrap()
        .config;
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let service = Arc::new(DnsService::new(Arc::new(config)));
    let server_handle = tokio::spawn(serve_tcp(listener, service));

    let mut stream = TcpStream::connect(addr).await.unwrap();
    let request = query_message("tcp.test.", RecordType::A);
    let wire = request.to_vec().unwrap();
    let request_len = u16::try_from(wire.len()).unwrap();
    stream.write_all(&request_len.to_be_bytes()).await.unwrap();
    stream.write_all(&wire).await.unwrap();
    stream.flush().await.unwrap();

    let mut length_bytes = [0_u8; 2];
    timeout(Duration::from_secs(2), stream.read_exact(&mut length_bytes))
        .await
        .expect("timed out waiting for TCP DNS response")
        .unwrap();
    let response_len = usize::from(u16::from_be_bytes(length_bytes));
    let mut response_wire = vec![0_u8; response_len];
    stream.read_exact(&mut response_wire).await.unwrap();
    let response = Message::from_vec(&response_wire).unwrap();

    assert_eq!(response.metadata.id, request.metadata.id);
    assert_eq!(answer_ip(&response), "203.0.113.9");
    assert_eq!(response.answers[0].ttl, 30);

    server_handle.abort();
}
