from services.bridge.kain_bridge import is_local_request


def test_bridge_rejects_untrusted_hosts_and_origins():
    assert is_local_request("127.0.0.1:8765", "http://127.0.0.1:8765", 8765)
    assert is_local_request("localhost:8765", None, 8765)
    assert not is_local_request("attacker.example:8765", None, 8765)
    assert not is_local_request("127.0.0.1:8765", "https://attacker.example", 8765)
    assert not is_local_request("127.0.0.1:8765", "null", 8765)
