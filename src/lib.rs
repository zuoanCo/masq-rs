//! Core building blocks for `masqd`, a memory-safe dnsmasq-compatible DNS/DHCP daemon.

pub mod cache;
pub mod config;
pub mod dns;
pub mod domain;

pub use config::{Config, ConfigError, ParsedConfig};
pub use dns::{DnsService, Transport, serve_tcp, serve_udp};
