import os
import redis
import time
from jinja2 import Template

# Configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379')
INPUT_STREAM = 'explained-findings'
OUTPUT_DIR = os.getenv('OUTPUT_DIR', '/reports')

# Simple HTML template for the audit report
TEMPLATE = """
<html>
  <head><title>Audit Report</title></head>
  <body>
    <h1>Audit Report</h1>
    <ul>
      {% for issue in issues %}
        <li><strong>{{ issue.issue_id }}</strong> ({{ issue.severity }}) in {{ issue.file }}:{{ issue.line }} - {{ issue.description }}</li>
      {% endfor %}
    </ul>
  </body>
</html>
"""


def main():
    client = redis.from_url(REDIS_URL)
    last_id = '0-0'
    issues = []
    print(f"Starting Report Service. Reading from stream: {INPUT_STREAM}")
    while True:
        entries = client.xread({INPUT_STREAM: last_id}, block=5000, count=10)
        if not entries:
            # No more messages, break if we have issues
            if issues:
                break
            continue

        for stream_name, messages in entries:
            for msg_id, data in messages:
                # Parse the explained finding
                issue = {k.decode(): v.decode() for k, v in data.items()}
                issues.append(issue)
                last_id = msg_id

    # Render and write the HTML report
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    report_html = Template(TEMPLATE).render(issues=issues)
    output_path = os.path.join(OUTPUT_DIR, 'report.html')
    with open(output_path, 'w') as f:
        f.write(report_html)
    print(f"Report generated at {output_path}")


if __name__ == '__main__':
    main() 