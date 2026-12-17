import json
import urllib.error
import urllib.request

from billing.errors import UpstreamError


def get_json(service: str, url: str):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"accept": "application/json"})) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as e:
        raise UpstreamError(service, e.code) from e
    except (urllib.error.URLError, ValueError) as e:
        raise UpstreamError(service, 0) from e
