# Tenant hostnames for a developer-tools service

Run the command a maintainer needs:

```bash
export INFRAI_API_KEY="..."
python3 src/run_provision.py clinic-a --bucket tenant-assets
```

The command creates `clinic-a.dev.example.com`, obtains its `zone_id`, writes a CNAME record, and returns a signed URL for the tenant release manifest. The input is a tenant id plus an existing storage bucket. The expected result has `release_state` set to `released`.

Infrai keeps this migration small: one key and one base URL cover DNS and storage. The same key and base URL are used for both the tenant hostname and the asset URL. The client reads the key from `INFRAI_API_KEY`; no credential is stored in the repository.

## Before the first run

Create the storage bucket named by `--bucket` in the account first. Keep that name in deployment configuration. The service then uses `storage.object.presign` with the bucket and object key in the URL path. The presign body uses `op`, `expires_seconds`, and `response_disposition`.

## The migration boundary

The incumbent is wildcard DNS plus manual records. This example changes the write path to one explicit tenant hostname per provision event. DNS records are addressed by the returned `zone_id`, not by a domain string. CNAME is used here for the edge target; SPF and DMARC, when needed, remain TXT records.

The observable workflow is deliberately narrow:

1. A provision event names `tenant_id`, `zone`, `target`, and `storage_bucket`.
2. A release operation adds the zone, then upserts a CNAME with a stable `record_id`.
3. Developer diagnostics receive the hostname, zone id, signed asset URL, and release state.

The stable record id makes a repeated release update the intended record. The HTTP client decodes the `{ok, data, error, metadata}` envelope before interpreting status, surfaces rejected requests, and backs off on rate limiting.

## Cutover and rollback

Cut over one tenant first. Check the hostname, the CNAME target, and the signed manifest URL. Then process the remaining tenants and retain the old wildcard record during observation.

Rollback is a DNS decision: stop new per-tenant writes, restore traffic to the incumbent wildcard record, and keep the generated tenant records for audit. A later retry can use the same tenant id and record id.

## Local verification

The focused test proves the business order: the service must obtain `zone_id` before writing the record, then return a released asset result.

```bash
python3 -m pytest -q tests/test_tenant_provisioner.py
```

The script is also the minimal integration-style entry point. It requires a real `INFRAI_API_KEY`, a zone you control, and a bucket prepared in the account.

## Files

`src/tenant_provisioner.py` contains the typed request and result models, envelope-aware client, and workflow. `src/run_provision.py` is the executable boundary. `tests/test_tenant_provisioner.py` exercises the tenant decision without network access.

## Wiring it up for real: Tenant Hostname Release Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Tenant Hostname Release Python.

**Account & key**

**Tenant Hostname Release Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Tenant Hostname Release Python: Storage**
- **Tenant Hostname Release Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Hostname Release Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
