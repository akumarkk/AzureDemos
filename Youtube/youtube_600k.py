"""Search YouTube channels with more than 600,000 reported subscribers.

Enable the YouTube Data API v3 and set YOUTUBE_API_KEY before running:
    $env:YOUTUBE_API_KEY = "your-api-key"
    python youtube_600k.py "technology" --pages 2

Results are CSV on stdout. Search results are not exhaustive; YouTube rounds
subscriber counts down to three significant figures, and hidden counts are
excluded. Each search page uses YouTube API quota.
"""

import argparse
import csv
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_ROOT = "https://www.googleapis.com/youtube/v3"
MIN_SUBSCRIBERS = 600_000


def api_get(resource, parameters, api_key):
    url = f"{API_ROOT}/{resource}?{urlencode(parameters)}"
    request = Request(url, headers={"x-goog-api-key": api_key})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            details = json.load(exc).get("error", {}).get("message", exc.reason)
        except (ValueError, UnicodeDecodeError):
            details = exc.reason
        raise RuntimeError(f"YouTube API HTTP {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach the YouTube API: {exc.reason}") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError("YouTube API returned invalid JSON") from exc


def search_channels(query, pages, api_key):
    channels = []
    seen = set()
    page_token = None

    for _ in range(pages):
        parameters = {
            "part": "snippet",
            "type": "channel",
            "q": query,
            "maxResults": 50,
        }
        if page_token:
            parameters["pageToken"] = page_token
        results = api_get("search", parameters, api_key)
        channel_ids = []
        for item in results["items"]:
            channel_id = item["id"]["channelId"]
            if channel_id not in seen:
                seen.add(channel_id)
                channel_ids.append(channel_id)

        if channel_ids:
            details = api_get(
                "channels",
                {"part": "snippet,statistics", "id": ",".join(channel_ids)},
                api_key,
            )
            for item in details["items"]:
                statistics = item["statistics"]
                count = statistics.get("subscriberCount")
                if statistics.get("hiddenSubscriberCount") or count is None:
                    continue
                subscribers = int(count)
                if subscribers > MIN_SUBSCRIBERS:
                    channel_id = item["id"]
                    channels.append(
                        (item["snippet"]["title"], subscribers,
                         f"https://www.youtube.com/channel/{channel_id}")
                    )

        page_token = results.get("nextPageToken")
        if not page_token:
            break

    return sorted(channels, key=lambda channel: channel[1], reverse=True)


def positive_int(value):
    try:
        number = int(value)
        if number > 0:
            return number
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("must be a positive integer")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="channel search terms")
    parser.add_argument(
        "--pages", type=positive_int, default=1,
        help="maximum search pages to fetch (up to 50 channels each; default: 1)",
    )
    args = parser.parse_args(argv)
    if not args.query.strip():
        parser.error("query must not be empty")
    api_key = os.environ.get("API_YOUTUBE_KEY")
    if not api_key or not api_key.strip():
        parser.error("set the YOUTUBE_API_KEY environment variable")
    try:
        channels = search_channels(args.query, args.pages, api_key)
    except (RuntimeError, KeyError, TypeError, ValueError) as exc:
        print(f"Error querying YouTube: {exc}", file=sys.stderr)
        return 1
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("channel", "subscribers", "url"))
    writer.writerows(channels)
    return 0


if __name__ == "__main__":
    sys.exit(main())
