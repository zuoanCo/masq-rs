use std::{
    collections::HashMap,
    sync::Mutex,
    time::{Duration, Instant},
};

use hickory_proto::{
    op::{Message, ResponseCode},
    rr::{DNSClass, RData, RecordType},
};

use crate::domain::normalize_name;

const MAX_CACHE_TTL_SECS: u32 = 86_400;

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct CacheKey {
    name: String,
    record_type: RecordType,
    dns_class: DNSClass,
    dnssec_ok: bool,
    has_edns: bool,
    udp_payload: Option<u16>,
    checking_disabled: bool,
}

impl CacheKey {
    pub fn from_request(request: &Message) -> Option<Self> {
        if request.queries.len() != 1 {
            return None;
        }
        let query = &request.queries[0];
        let edns = request.edns.as_ref();
        // Client-specific EDNS options (cookies, ECS, NSID, ...) must not be
        // shared through a cache keyed only by question metadata.
        if edns.is_some_and(|value| !value.options().options.is_empty()) {
            return None;
        }
        Some(Self {
            name: normalize_name(&query.name().to_ascii()),
            record_type: query.query_type(),
            dns_class: query.query_class(),
            dnssec_ok: edns.is_some_and(|value| value.flags().dnssec_ok),
            has_edns: edns.is_some(),
            udp_payload: edns.map(|value| value.max_payload()),
            checking_disabled: request.metadata.checking_disabled,
        })
    }
}

struct CacheEntry {
    message: Message,
    expires_at: Instant,
}

/// A bounded in-memory DNS answer cache with TTL-aware eviction.
pub struct DnsCache {
    capacity: usize,
    entries: Mutex<HashMap<CacheKey, CacheEntry>>,
}

impl DnsCache {
    pub fn new(capacity: usize) -> Self {
        Self {
            capacity,
            entries: Mutex::new(HashMap::new()),
        }
    }

    pub fn capacity(&self) -> usize {
        self.capacity
    }

    pub fn len(&self) -> usize {
        self.lock_entries().len()
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    pub fn get(&self, key: &CacheKey, request: &Message) -> Option<Message> {
        if self.capacity == 0 {
            return None;
        }

        let now = Instant::now();
        let mut entries = self.lock_entries();
        let entry = entries.get(key)?;
        if entry.expires_at <= now {
            entries.remove(key);
            return None;
        }

        let remaining = entry
            .expires_at
            .saturating_duration_since(now)
            .as_secs()
            .min(u64::from(u32::MAX)) as u32;
        let mut response = entry.message.clone();
        for record in response
            .answers
            .iter_mut()
            .chain(response.authorities.iter_mut())
            .chain(response.additionals.iter_mut())
        {
            record.ttl = record.ttl.min(remaining);
        }
        response.metadata.id = request.metadata.id;
        response.metadata.recursion_desired = request.metadata.recursion_desired;
        response.metadata.checking_disabled = request.metadata.checking_disabled;
        response.queries = request.queries.clone();
        Some(response)
    }

    pub fn insert(&self, key: CacheKey, message: Message) {
        if self.capacity == 0 || message.metadata.truncation {
            return;
        }
        let Some(ttl) = cache_ttl(&message) else {
            return;
        };
        let expires_at = Instant::now() + Duration::from_secs(u64::from(ttl));

        let mut entries = self.lock_entries();
        if !entries.contains_key(&key) && entries.len() >= self.capacity {
            let now = Instant::now();
            entries.retain(|_, entry| entry.expires_at > now);
            if entries.len() >= self.capacity {
                if let Some(eviction_key) = entries
                    .iter()
                    .min_by_key(|(_, entry)| entry.expires_at)
                    .map(|(key, _)| key.clone())
                {
                    entries.remove(&eviction_key);
                }
            }
        }
        entries.insert(
            key,
            CacheEntry {
                message,
                expires_at,
            },
        );
    }

    pub fn clear(&self) {
        self.lock_entries().clear();
    }

    fn lock_entries(&self) -> std::sync::MutexGuard<'_, HashMap<CacheKey, CacheEntry>> {
        self.entries
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }
}

fn cache_ttl(message: &Message) -> Option<u32> {
    let ttl = match message.metadata.response_code {
        ResponseCode::NoError if !message.answers.is_empty() => {
            message.answers.iter().map(|record| record.ttl).min()?
        }
        ResponseCode::NoError | ResponseCode::NXDomain => negative_ttl(message)?,
        _ => return None,
    };

    if ttl == 0 {
        None
    } else {
        Some(ttl.min(MAX_CACHE_TTL_SECS))
    }
}

fn negative_ttl(message: &Message) -> Option<u32> {
    message
        .authorities
        .iter()
        .filter_map(|record| match &record.data {
            RData::SOA(soa) => Some(record.ttl.min(soa.minimum)),
            _ => None,
        })
        .min()
}

#[cfg(test)]
mod tests {
    use std::net::{Ipv4Addr, Ipv6Addr};

    use hickory_proto::{
        op::{MessageType, OpCode, Query},
        rr::{
            Name, Record,
            rdata::{A, AAAA, SOA},
        },
    };

    use super::*;

    fn request(name: &str) -> Message {
        let mut message = Message::new(7, MessageType::Query, OpCode::Query);
        message.add_query(Query::query(Name::from_ascii(name).unwrap(), RecordType::A));
        message
    }

    fn positive_response(ttl: u32) -> Message {
        let mut message = Message::new(7, MessageType::Response, OpCode::Query);
        message.metadata.response_code = ResponseCode::NoError;
        message.queries = request("example.test.").queries;
        message.add_answer(Record::from_rdata(
            Name::from_ascii("example.test.").unwrap(),
            ttl,
            RData::A(A::from(Ipv4Addr::new(192, 0, 2, 10))),
        ));
        message
    }

    #[test]
    fn caches_positive_answers_and_updates_request_metadata() {
        let cache = DnsCache::new(4);
        let first = request("example.test.");
        let key = CacheKey::from_request(&first).unwrap();
        cache.insert(key.clone(), positive_response(60));

        let second = request("EXAMPLE.TEST.");
        let hit = cache.get(&key, &second).expect("cached response");
        assert_eq!(hit.metadata.id, second.metadata.id);
        assert_eq!(hit.queries[0].name(), second.queries[0].name());
        assert!(hit.answers[0].ttl <= 60);
        assert!(hit.answers[0].ttl > 0);
    }

    #[test]
    fn does_not_cache_zero_ttl_or_server_failures() {
        let cache = DnsCache::new(4);
        let first = request("example.test.");
        let key = CacheKey::from_request(&first).unwrap();
        cache.insert(key.clone(), positive_response(0));
        assert!(cache.get(&key, &first).is_none());

        let mut failure = positive_response(60);
        failure.metadata.response_code = ResponseCode::ServFail;
        cache.insert(key.clone(), failure);
        assert!(cache.get(&key, &first).is_none());
    }

    #[test]
    fn caches_negative_answers_using_soa_minimum() {
        let cache = DnsCache::new(4);
        let first = request("missing.test.");
        let key = CacheKey::from_request(&first).unwrap();
        let mut negative = Message::new(7, MessageType::Response, OpCode::Query);
        negative.metadata.response_code = ResponseCode::NXDomain;
        negative.queries = first.queries.clone();
        let soa = SOA::new(
            Name::from_ascii("ns.test.").unwrap(),
            Name::from_ascii("hostmaster.test.").unwrap(),
            1,
            3600,
            600,
            86_400,
            15,
        );
        negative.add_authority(Record::from_rdata(
            Name::from_ascii("test.").unwrap(),
            30,
            RData::SOA(soa),
        ));
        cache.insert(key.clone(), negative);

        let hit = cache.get(&key, &first).expect("negative answer cached");
        assert_eq!(hit.metadata.response_code, ResponseCode::NXDomain);
        assert!(hit.authorities[0].ttl <= 15);
    }

    #[test]
    fn evicts_soonest_expiring_entry_when_full() {
        let cache = DnsCache::new(2);
        let req_a = request("a.test.");
        let req_b = request("b.test.");
        let req_c = request("c.test.");
        let key_a = CacheKey::from_request(&req_a).unwrap();
        let key_b = CacheKey::from_request(&req_b).unwrap();
        let key_c = CacheKey::from_request(&req_c).unwrap();

        cache.insert(key_a.clone(), positive_response(10));
        cache.insert(key_b.clone(), positive_response(20));
        cache.insert(key_c.clone(), positive_response(30));

        assert_eq!(cache.len(), 2);
        assert!(cache.get(&key_a, &req_a).is_none());
        assert!(cache.get(&key_b, &req_b).is_some());
        assert!(cache.get(&key_c, &req_c).is_some());
    }

    #[test]
    fn cache_key_distinguishes_record_types_and_edns() {
        let mut a = request("example.test.");
        let mut aaaa = request("example.test.");
        aaaa.queries[0].set_query_type(RecordType::AAAA);
        let mut with_edns = a.clone();
        with_edns.set_edns(hickory_proto::op::Edns::new());
        let mut custom_payload = a.clone();
        let mut edns = hickory_proto::op::Edns::new();
        edns.set_max_payload(4096);
        custom_payload.set_edns(edns);

        assert_ne!(CacheKey::from_request(&a), CacheKey::from_request(&aaaa));
        assert_ne!(
            CacheKey::from_request(&a),
            CacheKey::from_request(&with_edns)
        );
        assert_ne!(
            CacheKey::from_request(&with_edns),
            CacheKey::from_request(&custom_payload)
        );

        let mut with_option = a.clone();
        let mut edns_with_option = hickory_proto::op::Edns::new();
        edns_with_option
            .options_mut()
            .insert(hickory_proto::rr::rdata::opt::EdnsOption::Unknown(
                65001,
                vec![1],
            ));
        with_option.set_edns(edns_with_option);
        assert!(CacheKey::from_request(&with_option).is_none());

        a.add_answer(Record::from_rdata(
            Name::from_ascii("example.test.").unwrap(),
            30,
            RData::AAAA(AAAA::from(Ipv6Addr::LOCALHOST)),
        ));
    }
}
