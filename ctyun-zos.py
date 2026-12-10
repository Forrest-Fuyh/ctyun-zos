#!/usr/bin/env python3
"""Minimal Tianyi Cloud ZOS (S3 SigV4) helper.

Reads AK/SK from ~/.config/ctyun-zos/config.ini.
Never prints the secret. Commands: test, put, head, list, url.
"""
import configparser
import datetime
import hashlib
import hmac
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

CONFIG = os.path.expanduser("~/.config/ctyun-zos/config.ini")


def load_config():
    cfg = configparser.ConfigParser()
    if not cfg.read(CONFIG):
        raise SystemExit(f"missing config: {CONFIG}")
    s = cfg["zos"]
    out = {k: s.get(k, "").strip() for k in
           ["access_key", "secret_key", "bucket", "endpoint", "region"]}
    if not out["access_key"] or out["access_key"].startswith("PUT_"):
        raise SystemExit("access_key not filled in config")
    if not out["secret_key"] or out["secret_key"].startswith("PUT_"):
        raise SystemExit("secret_key not filled in config")
    out["endpoint"] = out["endpoint"].replace("https://", "").replace("http://", "").strip("/")
    for field, env in [("bucket", "ZOS_BUCKET"), ("endpoint", "ZOS_ENDPOINT"), ("region", "ZOS_REGION")]:
        if os.environ.get(env):
            out[field] = os.environ[env].strip()
    return out


def sign(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def request(cfg, method, key="", query="", body=b"", headers_extra=None):
    bucket = cfg["bucket"]
    endpoint = cfg["endpoint"]
    region = cfg["region"] or "200000003329"
    host = f"{bucket}.{endpoint}"
    path = "/" + urllib.parse.quote(key, safe="/") if key else "/"
    url = f"https://{host}{path}"
    if query:
        url += "?" + query
    now = datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(body).hexdigest()
    headers = {
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
    }
    if headers_extra:
        headers.update(headers_extra)
    signed_headers = ";".join(sorted(headers.keys()))
    canonical_headers = "".join(f"{k}:{headers[k].strip()}\n" for k in sorted(headers.keys()))
    canonical_request = "\n".join([
        method, path, query, canonical_headers, signed_headers, payload_hash,
    ])
    scope = f"{date_stamp}/{region}/s3/aws4_request"
    string_to_sign = "\n".join([
        "AWS4-HMAC-SHA256", amz_date, scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])
    k_date = sign(("AWS4" + cfg["secret_key"]).encode("utf-8"), date_stamp)
    k_region = sign(k_date, region)
    k_service = sign(k_region, "s3")
    k_signing = sign(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    headers["Authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={cfg['access_key']}/{scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    req = urllib.request.Request(url, data=body if method in ("PUT", "POST") else None,
                                 method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def public_url(cfg, key):
    return f"https://{cfg['bucket']}.{cfg['endpoint']}/" + urllib.parse.quote(key, safe="/")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cfg = load_config()
    cmd = argv[1]
    if cmd == "test":
        status, _, body = request(cfg, "GET", query="list-type=2&prefix=xhs-products%2F&max-keys=5")
        print("status", status)
        print(body[:1000].decode("utf-8", "replace"))
        return 0 if status == 200 else 1
    if cmd == "list":
        prefix = argv[2] if len(argv) > 2 else "xhs-products/"
        q = "list-type=2&max-keys=100&prefix=" + urllib.parse.quote(prefix, safe="")
        status, _, body = request(cfg, "GET", query=q)
        print("status", status)
        print(body[:4000].decode("utf-8", "replace"))
        return 0 if status == 200 else 1
    if cmd == "put":
        local, key = argv[2], argv[3]
        public = "--public" in argv[4:]
        data = open(local, "rb").read()
        headers = {"content-type": "application/pdf" if key.lower().endswith(".pdf") else "application/octet-stream"}
        if public:
            headers["x-amz-acl"] = "public-read"
        status, _, body = request(cfg, "PUT", key=key, body=data, headers_extra=headers)
        print("status", status, "bytes", len(data))
        if body:
            print(body[:1000].decode("utf-8", "replace"))
        if status in (200, 201):
            print("url", public_url(cfg, key))
            return 0
        return 1
    if cmd == "head":
        status, headers, body = request(cfg, "HEAD", key=argv[2])
        print("status", status)
        for k in ("Content-Length", "Content-Type", "ETag", "Last-Modified"):
            if headers.get(k):
                print(k, headers.get(k))
        return 0 if status == 200 else 1
    if cmd == "url":
        print(public_url(cfg, argv[2]))
        return 0
    if cmd == "delete":
        status, _, body = request(cfg, "DELETE", key=argv[2])
        print("status", status)
        if body:
            print(body[:1000].decode("utf-8", "replace"))
        return 0 if status in (200, 204) else 1
    print("unknown command", cmd)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
