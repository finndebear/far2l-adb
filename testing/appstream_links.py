"""Check AppStream web links separately from offline schema validation."""
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


def check(url, fetch=urllib.request.urlopen, sleep=time.sleep):
    for attempt in range(3):
        try:
            with fetch(url, timeout=10) as response:
                response.read(1)
            return
        except urllib.error.HTTPError as error:
            error.close()
            if error.code not in (408, 429, 500, 502, 503, 504):
                raise
            message = str(error)
        except (urllib.error.URLError, TimeoutError) as error:
            message = str(error)
        if attempt < 2:
            sleep(2 ** attempt)
    print(f"::warning::Temporary failure checking {url} after 3 tries ({message})")


def validate(path):
    root = ET.parse(path).getroot()
    for url in sorted({node.text.strip() for node in root.iter()
                       if node.tag in ("url", "image", "video") and node.text}):
        if url.startswith(("https://", "http://")):
            check(url)


if __name__ == "__main__":
    validate(sys.argv[1])
