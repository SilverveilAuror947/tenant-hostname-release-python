from src.tenant_provisioner import TenantRequest, TenantResult, provision_tenant


class FakeClient:
    def __init__(self):
        self.calls = []

    def add_zone(self, domain):
        self.calls.append(("zone", domain))
        return {"data": {"zone_id": "zone-42"}}

    def upsert_record(self, zone_id, name, content, record_id):
        self.calls.append(("record", zone_id, name, content, record_id))
        return {"data": {"record_id": record_id}}

    def presign_asset(self, bucket, key):
        self.calls.append(("asset", bucket, key))
        return {"data": {"url": "https://tenant-assets.example/signed"}}


def test_provision_uses_zone_id_before_record_and_returns_release():
    client = FakeClient()
    result = provision_tenant(client, TenantRequest("clinic-a", "dev.example.com", "edge.example.net", "tenant-assets"))

    assert isinstance(result, TenantResult)
    assert result.hostname == "clinic-a.dev.example.com"
    assert result.release_state == "released"
    assert client.calls == [
        ("zone", "clinic-a.dev.example.com"),
        ("record", "zone-42", "@", "edge.example.net", "tenant-clinic-a"),
        ("asset", "tenant-assets", "tenants/clinic-a/release.json"),
    ]
