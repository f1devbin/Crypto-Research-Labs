"""XSS regression: markdown cannot inject javascript:, attributes, or protocol-relative URLs."""
import crl.site_render as H
from crl.course import md_to_html


def test_markdown_blocks_javascript_link():
    out = md_to_html("[x](javascript:alert(document.domain))")
    assert "<a " not in out and "javascript:alert(document.domain)" in out


def test_markdown_blocks_attribute_breakout():
    out = md_to_html('[x](" onmouseover="alert(1))')
    assert '" onmouseover=' not in out and "&quot;" in out


def test_markdown_blocks_protocol_relative_link():
    assert "<a " not in md_to_html("[x](//evil.example/path)")


def test_markdown_keeps_safe_links():
    out = md_to_html("[docs](https://example.com/a?b=1&c=2)")
    assert 'href="https://example.com/a?b=1&amp;c=2"' in out


def test_pages_have_content_security_policy():
    html = H.page(lang="en", hid=None, base="https://f1devbin.github.io/Crypto-Research-Labs/",
                  title="t", description="d", body="", charts={}, jsonld=[])
    assert 'http-equiv="Content-Security-Policy"' in html
    assert "script-src 'self' https://cdnjs.cloudflare.com" in html
    assert "object-src 'none'" in html
