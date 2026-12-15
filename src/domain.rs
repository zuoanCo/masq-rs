use hickory_proto::rr::Name;

/// Normalize a DNS name for case-insensitive, trailing-dot-insensitive comparisons.
pub fn normalize_name(name: &str) -> String {
    name.trim().trim_end_matches('.').to_ascii_lowercase()
}

/// Return true when `name` is equal to `suffix` or is a subdomain of `suffix`.
///
/// An empty suffix is treated as the DNS root and matches every name.
pub fn domain_matches(name: &str, suffix: &str) -> bool {
    let name = normalize_name(name);
    let suffix = normalize_name(suffix);
    if suffix.is_empty() {
        return true;
    }
    name == suffix
        || name
            .strip_suffix(&suffix)
            .is_some_and(|prefix| prefix.ends_with('.'))
}

pub fn names_equal(left: &Name, right: &Name) -> bool {
    normalize_name(&left.to_ascii()) == normalize_name(&right.to_ascii())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_exact_and_subdomain_names_only() {
        assert!(domain_matches("example.test.", "example.test"));
        assert!(domain_matches("www.example.test", "EXAMPLE.TEST."));
        assert!(!domain_matches("notexample.test", "example.test"));
        assert!(domain_matches("anything.test", ""));
    }
}
