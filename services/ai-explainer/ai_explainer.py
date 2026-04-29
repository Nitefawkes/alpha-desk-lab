import os
import time
import redis
import openai
import json

# Configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
INPUT_STREAM = 'audit-findings'
OUTPUT_STREAM = 'explained-findings'


def main():
    if not OPENAI_API_KEY:
        print('Error: OPENAI_API_KEY not set')
        return

    openai.api_key = OPENAI_API_KEY
    client = redis.from_url(REDIS_URL)
    last_id = '0-0'

    print(f'Starting AI Explainer. Reading from stream: {INPUT_STREAM}')
    while True:
        try:
            # Block until a new message arrives
            entries = client.xread({INPUT_STREAM: last_id}, block=5000, count=1)
            if not entries:
                continue

            for stream_name, messages in entries:
                for msg_id, data in messages:
                    # data is dict of {key: value}
                    finding = {k.decode() if isinstance(k, bytes) else k: (v.decode() if isinstance(v, bytes) else v)
                               for k, v in data.items()}
                    issue_id = finding.get('issue_id')
                    description = finding.get('description', '')

                    # Call OpenAI to generate explanation and severity in JSON
                    system_prompt = 'You are a blockchain security assistant. Respond only with JSON: {"explanation": string, "severity": string}.'
                    user_prompt = (
                        f"Analyze this finding and return a JSON with keys 'explanation' and 'severity' (LOW, MEDIUM, HIGH, CRITICAL): {description}"
                    )
                    response = openai.ChatCompletion.create(
                        model='gpt-3.5-turbo',
                        messages=[
                            {'role': 'system', 'content': system_prompt},
                            {'role': 'user', 'content': user_prompt}
                        ]
                    )
                    # Parse JSON output
                    content = response.choices[0].message.content.strip()
                    try:
                        result = json.loads(content)
                        explanation = result.get('explanation', '').strip()
                        severity = result.get('severity', 'MEDIUM').upper()
                    except Exception:
                        explanation = content
                        severity = 'MEDIUM'

                    # Publish explanation and severity to Redis stream
                    fields = [
                        ('issue_id', issue_id),
                        ('explanation', explanation),
                        ('severity', severity)
                    ]
                    flat_args = []
                    for key, val in fields:
                        flat_args.extend([key, val])

                    client.xadd(OUTPUT_STREAM, '*', *flat_args)
                    print(f"Explained issue {issue_id}, pushed to {OUTPUT_STREAM}")

                    last_id = msg_id
        except Exception as err:
            print('Error in ai-explainer:', err)
            time.sleep(5)


if __name__ == '__main__':
    main() 