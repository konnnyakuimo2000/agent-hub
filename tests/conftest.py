"""テスト共通の設定。テストは本物のネットワークに出ない。"""

import pytest

_LOCAL = {"localhost", "127.0.0.1", "::1", "testserver"}


@pytest.fixture(autouse=True)
def no_real_network(monkeypatch):
    """外の名前を引こうとしたら、その場で失敗させる。処理の中で失敗を握りつぶしても見逃さないよう、
    引こうとした名前を覚えておき、テストの終わりに失敗にする。"""
    import socket
    real = socket.getaddrinfo
    attempts: list[str] = []

    def guarded(host, *args, **kwargs):
        name = host.decode() if isinstance(host, bytes) else str(host)
        if name not in _LOCAL:
            attempts.append(name)
            raise OSError(f"テストから外の名前を引こうとした: {name}")
        return real(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", guarded)
    yield
    assert not attempts, f"テストが本物のネットワークに出ようとした: {sorted(set(attempts))}"
