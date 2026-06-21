import json

transcript_path = r'C:\Users\ASUS\.gemini\antigravity-ide\brain\d184c347-11b4-4d88-a4de-99f913d9e96f\.system_generated\logs\transcript.jsonl'

with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        try:
            step = json.loads(line)
            tool_calls = step.get('tool_calls', [])
            for tc in tool_calls:
                if tc.get('name') == 'write_to_file':
                    args = tc.get('args', {})
                    target = args.get('TargetFile', '')
                    if 'index.css' in target.lower():
                        content = args.get('CodeContent', '')
                        if content.startswith('"'):
                            content = json.loads(content)
                        print(f"Found index.css, length: {len(content)}")
                        if len(content) > 1000:
                            print(content[:200])
        except Exception as e:
            pass
