use std::{
    fs,
    net::{IpAddr, Ipv4Addr, SocketAddr},
    path::Path,
};

use hickory_proto::rr::Name;
use thiserror::Error;

pub const DEFAULT_DNS_PORT: u16 = 53;
pub const DEFAULT_CACHE_SIZE: usize = 150;
pub const DEFAULT_LOCAL_TTL: u32 = 0;
pub const DEFAULT_UPSTREAM_TIMEOUT_MS: u64 = 2_000;

#[derive(Debug, Error)]
pub enum ConfigError {
    #[error("failed to read configuration file: {0}")]
    Io(#[from] std::io::Error),

    #[error("line {line}: {message}")]
    Line { line: usize, message: String },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AddressRule {
    /// Lower-case DNS suffix without a trailing dot. An empty suffix is a wildcard.
    pub domains: Vec<String>,
    pub ips: Vec<IpAddr>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HostRecord {
    /// Lower-case exact host names without trailing dots.
    pub names: Vec<String>,
    pub ips: Vec<IpAddr>,
    pub ttl: Option<u32>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DomainUpstream {
    /// Lower-case DNS suffix without a trailing dot.
    pub domain: String,
    pub upstreams: Vec<SocketAddr>,
}

#[derive(Debug, Clone)]
pub struct Config {
    pub listen_addresses: Vec<IpAddr>,
    pub port: u16,
    pub cache_size: usize,
    pub local_ttl: u32,
    pub upstream_timeout_ms: u64,
    pub log_queries: bool,
    pub default_upstreams: Vec<SocketAddr>,
    pub domain_upstreams: Vec<DomainUpstream>,
    pub address_rules: Vec<AddressRule>,
    pub host_records: Vec<HostRecord>,
}

#[derive(Debug, Clone)]
pub struct ParsedConfig {
    pub config: Config,
    pub warnings: Vec<String>,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            // A safe default: unlike dnsmasq, do not expose a new listener on every
            // interface until the operator explicitly opts in.
            listen_addresses: vec![IpAddr::V4(Ipv4Addr::LOCALHOST)],
            port: DEFAULT_DNS_PORT,
            cache_size: DEFAULT_CACHE_SIZE,
            local_ttl: DEFAULT_LOCAL_TTL,
            upstream_timeout_ms: DEFAULT_UPSTREAM_TIMEOUT_MS,
            log_queries: false,
            default_upstreams: Vec::new(),
            domain_upstreams: Vec::new(),
            address_rules: Vec::new(),
            host_records: Vec::new(),
        }
    }
}

impl Config {
    pub fn from_file(path: impl AsRef<Path>) -> Result<ParsedConfig, ConfigError> {
        let contents = fs::read_to_string(path)?;
        Self::parse_str(&contents)
    }

    pub fn parse_str(input: &str) -> Result<ParsedConfig, ConfigError> {
        let mut config = Self::default();
        let mut warnings = Vec::new();

        for (index, raw_line) in input.lines().enumerate() {
            let line_no = index + 1;
            let line = raw_line.trim();
            if line.is_empty() || line.starts_with('#') {
                continue;
            }

            let (key, value) = match line.split_once('=') {
                Some((key, value)) => (key.trim(), value.trim()),
                None => (line, ""),
            };

            let result = match key {
                "listen-address" => parse_listen_address(&mut config, value),
                "port" => parse_port(&mut config, value),
                "cache-size" => parse_cache_size(&mut config, value),
                "local-ttl" => parse_local_ttl(&mut config, value),
                "upstream-timeout-ms" => parse_upstream_timeout(&mut config, value),
                "log-queries" => parse_log_queries(&mut config, value, &mut warnings),
                "no-resolv" => Ok(()),
                "server" => parse_server(&mut config, value),
                "address" => parse_address(&mut config, value),
                "host-record" => parse_host_record(&mut config, value),
                other => {
                    warnings.push(format!(
                        "line {line_no}: unsupported directive '{other}' ignored"
                    ));
                    Ok(())
                }
            };

            if let Err(message) = result {
                return Err(ConfigError::Line {
                    line: line_no,
                    message,
                });
            }
        }

        Ok(ParsedConfig { config, warnings })
    }

    pub fn listen_socket_addrs(&self) -> Vec<SocketAddr> {
        self.listen_addresses
            .iter()
            .copied()
            .map(|ip| SocketAddr::new(ip, self.port))
            .collect()
    }

    pub fn static_rule_count(&self) -> usize {
        self.address_rules.len() + self.host_records.len()
    }
}

fn parse_listen_address(config: &mut Config, value: &str) -> Result<(), String> {
    let ip = value
        .parse::<IpAddr>()
        .map_err(|_| format!("invalid listen address '{value}'"))?;
    if !config.listen_addresses.contains(&ip) {
        config.listen_addresses.push(ip);
    }
    Ok(())
}

fn parse_port(config: &mut Config, value: &str) -> Result<(), String> {
    let port = value
        .parse::<u16>()
        .map_err(|_| format!("invalid port '{value}'"))?;
    if port == 0 {
        return Err("port must be between 1 and 65535".to_owned());
    }
    config.port = port;
    Ok(())
}

fn parse_cache_size(config: &mut Config, value: &str) -> Result<(), String> {
    config.cache_size = value
        .parse::<usize>()
        .map_err(|_| format!("invalid cache size '{value}'"))?;
    Ok(())
}

fn parse_local_ttl(config: &mut Config, value: &str) -> Result<(), String> {
    config.local_ttl = value
        .parse::<u32>()
        .map_err(|_| format!("invalid local TTL '{value}'"))?;
    Ok(())
}

fn parse_upstream_timeout(config: &mut Config, value: &str) -> Result<(), String> {
    let timeout = value
        .parse::<u64>()
        .map_err(|_| format!("invalid upstream timeout '{value}'"))?;
    if !(50..=30_000).contains(&timeout) {
        return Err("upstream-timeout-ms must be between 50 and 30000".to_owned());
    }
    config.upstream_timeout_ms = timeout;
    Ok(())
}

fn parse_log_queries(
    config: &mut Config,
    value: &str,
    warnings: &mut Vec<String>,
) -> Result<(), String> {
    config.log_queries = true;
    if !value.is_empty() && value != "extra" {
        warnings.push(format!(
            "unsupported log-queries value '{value}'; query logging enabled"
        ));
    }
    Ok(())
}

fn parse_server(config: &mut Config, value: &str) -> Result<(), String> {
    if let Some(rest) = value.strip_prefix('/') {
        let (domains_part, address_part) = rest
            .rsplit_once('/')
            .ok_or_else(|| "domain-specific server must use /domain/address syntax".to_owned())?;
        let mut domains = Vec::new();
        for domain in domains_part.split('/').filter(|part| !part.is_empty()) {
            domains.push(validate_domain(domain)?);
        }
        if domains.is_empty() {
            return Err("domain-specific server requires at least one domain".to_owned());
        }
        let upstream = parse_socket_addr(address_part)?;
        for domain in domains {
            match config
                .domain_upstreams
                .iter_mut()
                .find(|entry| entry.domain == domain)
            {
                Some(entry) => {
                    if !entry.upstreams.contains(&upstream) {
                        entry.upstreams.push(upstream);
                    }
                }
                None => config.domain_upstreams.push(DomainUpstream {
                    domain,
                    upstreams: vec![upstream],
                }),
            }
        }
    } else {
        let upstream = parse_socket_addr(value)?;
        if !config.default_upstreams.contains(&upstream) {
            config.default_upstreams.push(upstream);
        }
    }
    Ok(())
}

fn parse_address(config: &mut Config, value: &str) -> Result<(), String> {
    let rest = value
        .strip_prefix('/')
        .ok_or_else(|| "address rule must use /domain/ip syntax".to_owned())?;
    let (domains_part, ip_part) = rest
        .rsplit_once('/')
        .ok_or_else(|| "address rule must use /domain/ip syntax".to_owned())?;

    let mut domains = Vec::new();
    for raw_domain in domains_part.split('/').filter(|part| !part.is_empty()) {
        if raw_domain == "#" {
            domains.push(String::new());
        } else {
            domains.push(validate_domain(raw_domain)?);
        }
    }
    if domains.is_empty() {
        return Err("address rule requires at least one domain".to_owned());
    }

    let ip = ip_part
        .parse::<IpAddr>()
        .map_err(|_| format!("invalid address rule IP '{ip_part}'"))?;
    config.address_rules.push(AddressRule {
        domains,
        ips: vec![ip],
    });
    Ok(())
}

fn parse_host_record(config: &mut Config, value: &str) -> Result<(), String> {
    let parts: Vec<&str> = value
        .split(',')
        .map(str::trim)
        .filter(|part| !part.is_empty())
        .collect();
    if parts.len() < 2 {
        return Err("host-record requires a name and at least one IP address".to_owned());
    }

    let first_ip = parts
        .iter()
        .position(|part| part.parse::<IpAddr>().is_ok())
        .ok_or_else(|| "host-record requires at least one IP address".to_owned())?;
    if first_ip == 0 {
        return Err("host-record requires at least one host name before its IPs".to_owned());
    }

    let mut names = Vec::with_capacity(first_ip);
    for raw_name in &parts[..first_ip] {
        names.push(validate_domain(raw_name)?);
    }

    let trailing = &parts[first_ip..];
    let mut ips = Vec::new();
    let mut ttl = None;
    for (index, part) in trailing.iter().enumerate() {
        if let Ok(ip) = part.parse::<IpAddr>() {
            ips.push(ip);
        } else if index + 1 == trailing.len() {
            let value = part
                .parse::<u32>()
                .map_err(|_| format!("invalid host-record field '{part}'"))?;
            ttl = Some(value);
        } else {
            return Err(format!("invalid host-record field '{part}'"));
        }
    }
    if ips.is_empty() {
        return Err("host-record requires at least one IP address".to_owned());
    }

    config.host_records.push(HostRecord { names, ips, ttl });
    Ok(())
}

fn parse_socket_addr(raw: &str) -> Result<SocketAddr, String> {
    let value = raw.trim();
    if value.is_empty() {
        return Err("upstream address must not be empty".to_owned());
    }

    if let Some(rest) = value.strip_prefix('[') {
        let end = rest
            .find(']')
            .ok_or_else(|| format!("missing closing bracket in upstream '{raw}'"))?;
        let ip = rest[..end]
            .parse::<IpAddr>()
            .map_err(|_| format!("invalid upstream IP '{raw}'"))?;
        let suffix = &rest[end + 1..];
        let port = if suffix.is_empty() {
            DEFAULT_DNS_PORT
        } else if let Some(port) = suffix.strip_prefix('#') {
            parse_port_number(port, raw)?
        } else {
            return Err(format!("invalid upstream syntax '{raw}'"));
        };
        return Ok(SocketAddr::new(ip, port));
    }

    let (ip_part, port) = match value.rsplit_once('#') {
        Some((ip_part, port)) => (ip_part, parse_port_number(port, raw)?),
        None => (value, DEFAULT_DNS_PORT),
    };
    let ip = ip_part
        .parse::<IpAddr>()
        .map_err(|_| format!("invalid upstream IP '{raw}'"))?;
    Ok(SocketAddr::new(ip, port))
}

fn parse_port_number(raw: &str, full: &str) -> Result<u16, String> {
    let port = raw
        .parse::<u16>()
        .map_err(|_| format!("invalid upstream port in '{full}'"))?;
    if port == 0 {
        return Err(format!("upstream port must be non-zero in '{full}'"));
    }
    Ok(port)
}

fn validate_domain(raw: &str) -> Result<String, String> {
    let cleaned = raw.trim().trim_end_matches('.');
    if cleaned.is_empty() {
        return Err("DNS name must not be empty".to_owned());
    }
    let fqdn = format!("{cleaned}.");
    Name::from_ascii(&fqdn).map_err(|_| format!("invalid DNS name '{raw}'"))?;
    Ok(cleaned.to_ascii_lowercase())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_supported_dnsmasq_subset() {
        let input = r#"
# core listener
listen-address=127.0.0.1
listen-address=::1
port=5353
no-resolv
server=1.1.1.1
server=/corp.example/10.0.0.53#5353
address=/example.test/192.0.2.10
host-record=router.lan,lan-gateway.lan,192.168.1.1,192.168.1.2,120
cache-size=2048
local-ttl=60
log-queries
"#;

        let parsed = Config::parse_str(input).expect("config should parse");
        let config = parsed.config;
        assert!(parsed.warnings.is_empty());
        assert_eq!(config.port, 5353);
        assert_eq!(
            config.listen_addresses,
            vec![
                IpAddr::V4(Ipv4Addr::LOCALHOST),
                "::1".parse::<IpAddr>().unwrap()
            ]
        );
        assert_eq!(
            config.default_upstreams,
            vec!["1.1.1.1:53".parse().unwrap()]
        );
        assert_eq!(config.domain_upstreams.len(), 1);
        assert_eq!(config.domain_upstreams[0].domain, "corp.example");
        assert_eq!(
            config.domain_upstreams[0].upstreams,
            vec!["10.0.0.53:5353".parse().unwrap()]
        );
        assert_eq!(config.cache_size, 2048);
        assert_eq!(config.local_ttl, 60);
        assert!(config.log_queries);
        assert_eq!(config.address_rules.len(), 1);
        assert_eq!(
            config.host_records[0].names,
            vec!["router.lan", "lan-gateway.lan"]
        );
        assert_eq!(config.host_records[0].ips.len(), 2);
        assert_eq!(config.host_records[0].ttl, Some(120));
    }

    #[test]
    fn parses_bracketed_ipv6_upstream() {
        let parsed = Config::parse_str("server=[2001:db8::1]#5353\n").unwrap();
        assert_eq!(
            parsed.config.default_upstreams,
            vec!["[2001:db8::1]:5353".parse().unwrap()]
        );
    }

    #[test]
    fn wildcard_address_rule_is_supported() {
        let parsed = Config::parse_str("address=/#/0.0.0.0\n").unwrap();
        assert_eq!(parsed.config.address_rules[0].domains, vec![String::new()]);
        assert_eq!(
            parsed.config.address_rules[0].ips,
            vec![IpAddr::V4(Ipv4Addr::UNSPECIFIED)]
        );
    }

    #[test]
    fn reports_unsupported_directives_as_warnings() {
        let parsed = Config::parse_str("bogus-priv\nuser=nobody\n").unwrap();
        assert_eq!(parsed.warnings.len(), 2);
        assert!(parsed.warnings[0].contains("bogus-priv"));
    }

    #[test]
    fn invalid_directive_includes_line_number() {
        let err = Config::parse_str("port=not-a-port\n").unwrap_err();
        match err {
            ConfigError::Line { line, message } => {
                assert_eq!(line, 1);
                assert!(message.contains("invalid port"));
            }
            other => panic!("unexpected error: {other}"),
        }
    }
}
