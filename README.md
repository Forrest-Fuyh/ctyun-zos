# ctyun-zos

A minimal, dependency-free command-line helper for **China Telecom Tianyi Cloud
ZOS** (an S3-compatible object storage service). It signs requests with
AWS Signature Version 4 using only the Python standard library — no `boto3`,
no third-party packages.

Built during **MLH Global Hack Week: Open Source Week (December 4–10, 2026)**;
the script was written on December 9, 2026.

## Why this exists

I sell digital tutorials (e.g. on Xiaohongshu) and needed a self-hosted way to
deliver files to buyers: upload a PDF to my own ZOS bucket, make it
public-read, and share the direct download link — instead of relying on a
third-party file host. This tool does exactly that, and nothing more.

## Features

- `test` — verify credentials and bucket access (lists a few objects)
- `put <local-file> <object-key> [--public]` — upload a file; prints its public URL
- `head <object-key>` — show size, content type, ETag and last-modified
- `list [prefix]` — list objects under a prefix
- `url <object-key>` — print the public URL for an object key
- `delete <object-key>` — delete an object

## Install

Requires Python 3.8+ and nothing else.

```bash
chmod +x ctyun-zos.py
```

## Configure

Credentials live **outside the code**, in `~/.config/ctyun-zos/config.ini`
(permissions `600` — readable only by you). Copy the example and fill it in:

```bash
mkdir -p ~/.config/ctyun-zos
cp config.ini.example ~/.config/ctyun-zos/config.ini
chmod 600 ~/.config/ctyun-zos/config.ini
```

`config.ini.example`:

```ini
[zos]
access_key = PUT_YOUR_ACCESS_KEY_HERE
secret_key = PUT_YOUR_SECRET_KEY_HERE
bucket = your-bucket-name
endpoint = hangzhou7.zos.ctyun.cn
region = 200000003329
```

`bucket`, `endpoint` and `region` can also be overridden with the
`ZOS_BUCKET`, `ZOS_ENDPOINT` and `ZOS_REGION` environment variables.

> **Never commit your real `config.ini`, and never paste your AK/SK into
> code, issues or screenshots.** The script refuses to run while the keys
> still start with `PUT_`, and it never prints the secret key.

## Usage

```bash
# Check the connection
./ctyun-zos.py test

# Upload a PDF and make it publicly readable, then print its URL
./ctyun-zos.py put ./tutorial-v3.pdf xhs-products/tutorial-v3.pdf --public

# Just print the public URL for an object
./ctyun-zos.py url xhs-products/tutorial-v3.pdf

# List objects, check one, delete one
./ctyun-zos.py list xhs-products/
./ctyun-zos.py head xhs-products/tutorial-v3.pdf
./ctyun-zos.py delete xhs-products/old-file.pdf
```

## How it works

ZOS speaks the S3 API, so the tool builds SigV4-signed HTTP requests by
hand: canonical request → string-to-sign → HMAC-SHA256 signing key chain
(`AWS4` + secret → date → region → `s3` → `aws4_request`). Uploads are plain
`PUT` requests; public delivery uses the `x-amz-acl: public-read` header and
the virtual-hosted URL `https://<bucket>.<endpoint>/<key>`.

## License

MIT — see [LICENSE](LICENSE).
