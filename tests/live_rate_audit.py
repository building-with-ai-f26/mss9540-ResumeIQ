"""Manual Build 3 audit. Run only within an approved live OpenRouter budget."""
from collections import Counter
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ORIGIN = 'https://mss9540-resumeiq.onrender.com'
EXPECTED_VISITOR_LIMIT = 3
PAYLOAD = json.dumps({
    'resume': 'Fictional intern summarized five customer interviews.',
    'job_description': 'Product intern summarizes interviews and writes reports.',
    'mode': 'ai',
}).encode()


def main():
    counts = Counter()
    retry_after = None
    for number in range(1, 31):
        request = Request(ORIGIN + '/api/analyze', PAYLOAD, {
            'Content-Type': 'application/json',
            'Origin': ORIGIN,
        })
        try:
            with urlopen(request, timeout=90) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
            retry_after = error.headers.get('Retry-After', '')
            error.close()
        except (URLError, TimeoutError):
            print(f'Stopped on request {number}: connection failed or timed out.')
            break
        counts[status] += 1
        if status == 429 and retry_after.isdigit() and int(retry_after) > 0:
            continue
        if status == 200 and counts[200] <= EXPECTED_VISITOR_LIMIT and counts[429] == 0:
            continue
        print(f'Stopped on request {number}: unexpected HTTP status or quota behavior.')
        break

    print('HTTP counts:', dict(counts))
    if retry_after:
        print('Last Retry-After:', retry_after)
    passed = sum(counts.values()) == 30 and counts[429] >= 30 - EXPECTED_VISITOR_LIMIT
    if passed:
        print('PASS: fresh quota' if counts[200] == EXPECTED_VISITOR_LIMIT else 'PASS: quota was already partly or fully used')
    else:
        print('INCOMPLETE: check OpenRouter Activity before retrying.')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
