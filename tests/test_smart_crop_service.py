from src.smart_crop_service import CropRequest, CropService, Tenant


class FakeClient:
    def __init__(self) -> None:
        self.calls = []

    def create_bucket(self, name):
        self.calls.append(("bucket", name))

    def smart_crop(self, image, aspect):
        self.calls.append(("crop", image, aspect))
        return {"url": "data:image/jpeg;base64,cGl4ZWxz"}

    def put_variant(self, bucket, key, data_base64):
        self.calls.append(("put", bucket, key, data_base64))


def test_publish_stores_one_variant_for_each_requested_aspect():
    client = FakeClient()
    service = CropService(client)
    tenant = Tenant("studio-7", "studio-7-assets")

    keys = service.publish_variants(tenant, CropRequest("uploads/cover.jpg", ("1:1", "16:9")))

    assert keys == ["studio-7/cover.jpg-1x1.jpg", "studio-7/cover.jpg-16x9.jpg"]
    assert client.calls == [
        ("crop", "uploads/cover.jpg", "1:1"),
        ("put", "studio-7-assets", "studio-7/cover.jpg-1x1.jpg", "cGl4ZWxz"),
        ("crop", "uploads/cover.jpg", "16:9"),
        ("put", "studio-7-assets", "studio-7/cover.jpg-16x9.jpg", "cGl4ZWxz"),
    ]


def test_inactive_tenant_cannot_publish():
    service = CropService(FakeClient())
    try:
        service.publish_variants(Tenant("studio-7", "studio-7-assets", False), CropRequest("cover.jpg", ("1:1",)))
    except ValueError as error:
        assert str(error) == "tenant account is inactive"
    else:
        raise AssertionError("inactive tenant was allowed to publish")
