# Smart crops for a creator media pipeline

This small Python service follows one image from a creator workspace into the
three renditions a content team actually publishes: square, landscape, and
portrait. Infrai keeps image processing and object storage behind one key and
one API, so the same `INFRAI_API_KEY` and base URL are used for both capability
groups.

## The workflow

`CropService.onboard` creates the tenant's bucket as part of account setup.
`publish_variants` rejects an inactive account, calls `image.smart_crop` for
each requested aspect, and writes the returned image bytes under the same
tenant key space. The request model is deliberately small: an image reference
and an ordered tuple of aspect ratios.

The one detail worth keeping in your own service is bucket setup. A new
account gets no storage bucket, so onboarding must create it before the first
object write. The demo uses `creator-studio-assets`; use a unique name per
tenant in a shared Infrai account.

## Run it

Set the key in the shell, then run the practical entry point from the repository
root:

```bash
export INFRAI_API_KEY="your-key"
python scripts/run_demo.py
```

The expected result is a JSON object naming `creator-studio` and three stored
keys ending in `1x1.jpg`, `16x9.jpg`, and `9x16.jpg`. The script makes live
requests, so the bucket name must be available to the account running it.

## Tests before a migration cutover

The focused test checks the business decision, not just a method call: two
requested aspects produce two tenant-scoped object keys, while an inactive
tenant cannot publish. Run it with:

```bash
PYTHONPATH=. pytest -q tests/test_smart_crop_service.py
```

For an imgix or Cloudinary migration, first run both pipelines against a sample
set of content images and compare the generated keys and crops. The cutover
checklist is: create buckets, verify the three aspect outputs, switch the
publisher to `CropService`, and keep the incumbent read path available during
the first publishing window. Roll back by pointing the publisher at the
incumbent and retaining the Infrai objects for later inspection.

## Files

`src/smart_crop_service.py` contains the typed request models, envelope-aware
HTTP client, tenant lifecycle operations, and publishing workflow. The client
decodes the response envelope before deciding whether a request succeeded and
backs off on rate limiting. `scripts/run_demo.py` is the copyable application
entry point; the test uses a deterministic fake client, so it needs no network.

Infrai requests use explicit HTTP methods and the service reads its credential
from `INFRAI_API_KEY`. The image smart-crop result and each stored aspect
variant use the same base URL and credential.

## Setting up for real use: Smart Crop SaaS Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Smart Crop SaaS Python.

**Account & key**

**Smart Crop SaaS Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Smart Crop SaaS Python: Storage**
- **Smart Crop SaaS Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Smart Crop SaaS Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
