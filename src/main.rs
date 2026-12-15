use std::{path::PathBuf, sync::Arc};

use anyhow::{Context, Result, bail};
use clap::{Parser, Subcommand};
use masq_rs::{Config, DnsService, serve_tcp, serve_udp};
use tokio::{
    net::{TcpListener, UdpSocket},
    task::JoinSet,
};
use tracing::{info, warn};
use tracing_subscriber::EnvFilter;

#[derive(Debug, Parser)]
#[command(
    name = "masqd",
    version,
    about = "A memory-safe, dnsmasq-compatible DNS/DHCP daemon"
)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Debug, Subcommand)]
enum Command {
    /// Validate a configuration file and print its effective summary.
    Check {
        /// Path to a dnsmasq-style configuration file.
        #[arg(short, long, value_name = "FILE")]
        config: PathBuf,

        /// Treat unsupported directives as errors instead of warnings.
        #[arg(long)]
        strict: bool,
    },

    /// Start the DNS server.
    Run {
        /// Path to a dnsmasq-style configuration file.
        #[arg(short, long, value_name = "FILE")]
        config: PathBuf,

        /// Treat unsupported directives as errors instead of warnings.
        #[arg(long)]
        strict: bool,
    },
}

#[tokio::main]
async fn main() -> Result<()> {
    let cli = Cli::parse();

    match cli.command {
        Command::Check { config, strict } => check_config(&config, strict),
        Command::Run { config, strict } => run_server(&config, strict).await,
    }
}

fn check_config(path: &PathBuf, strict: bool) -> Result<()> {
    let parsed = Config::from_file(path)
        .with_context(|| format!("failed to load configuration from {}", path.display()))?;
    for warning in &parsed.warnings {
        eprintln!("warning: {warning}");
    }
    if strict && !parsed.warnings.is_empty() {
        bail!(
            "configuration contains {} unsupported directive warning(s)",
            parsed.warnings.len()
        );
    }

    print_config_summary(&parsed.config);
    println!("configuration: OK");
    Ok(())
}

async fn run_server(path: &PathBuf, strict: bool) -> Result<()> {
    init_tracing();

    let parsed = Config::from_file(path)
        .with_context(|| format!("failed to load configuration from {}", path.display()))?;
    for warning in &parsed.warnings {
        warn!(%warning, "configuration warning");
    }
    if strict && !parsed.warnings.is_empty() {
        bail!(
            "configuration contains {} unsupported directive warning(s)",
            parsed.warnings.len()
        );
    }

    print_config_summary(&parsed.config);
    let config = Arc::new(parsed.config);
    let service = Arc::new(DnsService::new(Arc::clone(&config)));
    let mut tasks = JoinSet::new();

    for address in config.listen_socket_addrs() {
        let udp_socket = Arc::new(
            UdpSocket::bind(address)
                .await
                .with_context(|| {
                    format!(
                        "failed to bind DNS UDP socket on {address}; use a port above 1024 for unprivileged runs"
                    )
                })?,
        );
        let tcp_listener = TcpListener::bind(address)
            .await
            .with_context(|| format!("failed to bind DNS TCP listener on {address}"))?;

        info!(%address, "listening for DNS over UDP and TCP");
        tasks.spawn(serve_udp(Arc::clone(&udp_socket), Arc::clone(&service)));
        tasks.spawn(serve_tcp(tcp_listener, Arc::clone(&service)));
    }

    if tasks.is_empty() {
        bail!("no listen addresses configured");
    }

    tokio::select! {
        signal = tokio::signal::ctrl_c() => {
            signal.context("failed to install Ctrl-C handler")?;
            info!("shutdown signal received");
        }
        result = tasks.join_next() => {
            match result {
                Some(Ok(Ok(()))) => warn!("a listener exited unexpectedly"),
                Some(Ok(Err(error))) => return Err(error).context("listener failed"),
                Some(Err(error)) => return Err(error).context("listener task panicked"),
                None => bail!("all listener tasks exited"),
            }
        }
    }

    tasks.abort_all();
    while tasks.join_next().await.is_some() {}
    info!("shutdown complete");
    Ok(())
}

fn init_tracing() {
    let filter = EnvFilter::try_from_default_env()
        .unwrap_or_else(|_| EnvFilter::new("masq_rs=info,masqd=info,warn"));
    tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_target(false)
        .compact()
        .init();
}

fn print_config_summary(config: &Config) {
    let listen = config
        .listen_socket_addrs()
        .into_iter()
        .map(|address| address.to_string())
        .collect::<Vec<_>>()
        .join(", ");
    println!("listen: {listen}");
    println!(
        "upstreams: {} default, {} domain-specific",
        config.default_upstreams.len(),
        config.domain_upstreams.len()
    );
    println!(
        "static rules: {} ({} address rules, {} host records)",
        config.static_rule_count(),
        config.address_rules.len(),
        config.host_records.len()
    );
    println!(
        "cache: {} entries, local TTL {}s, upstream timeout {}ms",
        config.cache_size, config.local_ttl, config.upstream_timeout_ms
    );
}
