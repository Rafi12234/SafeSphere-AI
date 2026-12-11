from types import SimpleNamespace
from io import BytesIO
from unittest.mock import Mock
import hashlib
import socket
import pytest
from botocore.exceptions import ClientError
from app import media_download,media_storage

def test_cdn_hosts_and_magic_are_strict():
    assert media_download.source_host("https://scontent.fbcdn.net/file.jpg","image")=="scontent.fbcdn.net"
    assert media_download.source_host("https://media4.giphy.com/gif.gif","gif")=="media4.giphy.com"
    for url in ("http://scontent.fbcdn.net/a","https://evil.fbcdn.net.attacker.test/a","https://127.0.0.1/a",
                "https://user@scontent.fbcdn.net/a","https://scontent.fbcdn.net/a?access_token=secret",
                "https://giphy.com/gifs/a"):
        assert media_download.source_host(url,"gif") is None
    assert media_download.detect_mime("gif",b"GIF89a123","image/gif")=="image/gif"
    assert media_download.detect_mime("video",b"1234ftypmp42","video/mp4")=="video/mp4"
    with pytest.raises(media_download.MediaUnavailable):
        media_download.detect_mime("gif",b"\xff\xd8\xff","image/jpeg")
    with pytest.raises(media_download.MediaUnavailable):
        media_download.detect_mime("video",b"<html>","video/mp4")

def test_dns_private_address_rejected(monkeypatch):
    monkeypatch.setattr(socket,"getaddrinfo",lambda *a,**k:[(socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443))])
    with pytest.raises(media_download.MediaUnavailable):
        media_download.public_address("scontent.fbcdn.net")

def test_storage_put_is_conditional_and_verified():
    obj=media_storage.PrivateStorage.__new__(media_storage.PrivateStorage)
    obj.bucket="private-ci"
    obj.client=Mock()
    payload=b"GIF89a123"
    sha=hashlib.sha256(payload).hexdigest()
    key=media_storage.object_key("w","c",sha)
    head={"ContentLength":len(payload),"ContentType":"image/gif","Metadata":{"sha256":sha}}
    obj.client.head_object.side_effect=[ClientError({"Error":{"Code":"404"}},"HeadObject"),head]
    obj.put_verified(key,BytesIO(payload),sha,len(payload),"image/gif")
    args=obj.client.put_object.call_args.kwargs
    assert args["IfNoneMatch"]=="*" and "ACL" not in args and args["Metadata"]["sha256"]==sha
    assert args["ContentLength"]==len(payload)
    obj.client.reset_mock()
    obj.client.head_object.side_effect=None
    obj.client.head_object.return_value=head
    obj.put_verified(key,BytesIO(payload),sha,len(payload),"image/gif")
    obj.client.put_object.assert_not_called()
    obj.client.head_object.return_value={**head,"ContentLength":1}
    with pytest.raises(media_storage.StorageError):
        obj.put_verified(key,BytesIO(payload),sha,len(payload),"image/gif")
