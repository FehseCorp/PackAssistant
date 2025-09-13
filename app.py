import os
import time
import json
from pathlib import Path
from flask import Flask, render_template_string, request
import requests
import logging

# Optional: load environment variables from a .env file if present (for local dev)
try:
    from dotenv import load_dotenv
    # Load .env located next to this file to avoid CWD issues
    env_path = Path(__file__).resolve().parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    else:
        # Fallback to default search from current working directory
        load_dotenv()
except Exception:
    # Continue without .env if python-dotenv is not available
    pass

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)


@app.route('/', methods=['GET', 'POST'])
def home():
    question = ''
    ref_urls = 'https://raw.githubusercontent.com/Azure/AzureMonitorStarterPacks/refs/heads/main/Docs/authoring.md,https://raw.githubusercontent.com/Azure/AzureMonitorStarterPacks/refs/heads/main/Packs/PacksDef.json'
    answer = ''
    if request.method == 'POST':
        question = request.form.get('question', '')
        ref_urls = request.form.get('ref_urls', '').strip()
        try:
            context_text, url_report = fetch_multi_url_context(ref_urls)
            answer = azure_chat_completion(
                question,
                context_text=context_text,
                ref_url=url_report
            )
        except Exception as e:
            answer = f"Error: {str(e)}"
    return render_template_string('''
        <style>
            :root { --ui-font: "Segoe UI", Tahoma, Geneva, Verdana, Arial, sans-serif; }
            html, body { font-family: var(--ui-font); }
            h1 { font-family: var(--ui-font); font-weight: 600; }
            label, input, textarea, button { font-family: var(--ui-font); font-size: 16px; }
            button { padding: 6px 12px; }
            /* Force much taller answer box */
            #answer {
                width: 50%;
                min-height: 500px;
                height: 70vh !important; /* viewport based */
                box-sizing: border-box;
                resize: both;
                overflow: auto;
            }
        </style>
        <h1>Azure Monitoring Packs - Author a pack</h1>
        <p>Use the form below to authoring Azure Monitoring Packs and create your own pack. For example:
                                  <br> - I need to create simple pack to monitor event id 9000 in a windows server. Can you help providing a pack?
                                  </p>
        <form method="post">
            <label for="question">Question:</label><br>
            <textarea id="question" name="question" rows="4" cols="100">{{ question }}</textarea><br><br>
            <label for="ref_urls">Reference URLs (comma or newline separated):</label><br>
            <textarea id="ref_urls" name="ref_urls" rows="3" cols="100" placeholder="https://example.com/page1, https://example.com/page2">{{ ref_urls }}</textarea><br><br>
            <button type="submit">Submit Question</button><br><br>
            <label for="answer">Answer:</label><br>
            <textarea id="answer" name="answer" cols="100" readonly style="height:70vh;">{{ answer }}</textarea><br><br>
        </form>
    ''', question=question, ref_urls=ref_urls, answer=answer)


@app.route('/config-check')
def config_check():
    """Dev-only: returns booleans indicating whether required env vars are present.
    Does not expose actual values. Remove or protect in production.
    """
    keys = [
        'AZURE_OPENAI_ENDPOINT',
        'AZURE_OPENAI_API_KEY',
        'AZURE_OPENAI_DEPLOYMENT',
        'AZURE_OPENAI_API_VERSION',
    ]
    status = {k: bool(os.getenv(k)) for k in keys}
    env_path = str((Path(__file__).resolve().parent / '.env'))
    return {
        'env_file': env_path,
        'env_file_exists': Path(env_path).exists(),
        'vars_present': status,
    }


def azure_chat_completion(user_question: str, *, context_text: str = '', ref_url: str = '') -> str:
    """Call Azure AI Foundry (Azure OpenAI) chat completions endpoint and return the first message content.

    Required environment variables (for local dev):
    - AZURE_OPENAI_ENDPOINT: e.g., https://<resource>.openai.azure.com or https://<resource>.services.ai.azure.com
    - AZURE_OPENAI_API_KEY: your Azure OpenAI API key
    - AZURE_OPENAI_DEPLOYMENT: the deployment name (model deployment)
    Optional:
    - AZURE_OPENAI_API_VERSION: defaults to '2025-04-01-preview'
    """
    if not user_question.strip():
        return "Please enter a question."

    endpoint = os.getenv('AZURE_OPENAI_ENDPOINT', '').rstrip('/')
    api_key = os.getenv('AZURE_OPENAI_API_KEY', '')
    deployment = os.getenv('AZURE_OPENAI_DEPLOYMENT', '')
    api_version = os.getenv('AZURE_OPENAI_API_VERSION', '2025-04-01-preview')

    # Basic validation and helpful hints for common misconfigurations
    if "cognitiveservices.azure.com" in endpoint:
        raise RuntimeError(
            "The endpoint domain appears to be for Azure Cognitive Services (cognitiveservices.azure.com). "
            "Azure OpenAI endpoints typically use openai.azure.com or services.ai.azure.com. "
            "Example: https://<your-resource>.openai.azure.com or https://<your-resource>.services.ai.azure.com"
        )
    if not ("openai.azure.com" in endpoint or "services.ai.azure.com" in endpoint):
        logging.warning("Endpoint does not contain openai.azure.com or services.ai.azure.com: %s", endpoint)

    if not endpoint or not api_key or not deployment:
        missing = [
            name for name, val in [
                ('AZURE_OPENAI_ENDPOINT', endpoint),
                ('AZURE_OPENAI_API_KEY', api_key),
                ('AZURE_OPENAI_DEPLOYMENT', deployment),
            ] if not val
        ]
        raise RuntimeError(
            "Missing configuration: " + ", ".join(missing) +
            ". Set these as environment variables or in a .env file for local development."
        )

    url = f"{endpoint}/openai/deployments/{deployment}/chat/completions?api-version={api_version}"
    headers = {
        'api-key': api_key,
        'Content-Type': 'application/json',
    }
    # system_instructions = (
    #     "You are a music expert assistant, very happy about helping people to know more about any kind of music! Answer primarily using the provided reference content but you can search the internet if the content doesn't contain any info about the question. "
    #     "If the content does not contain the answer, say you are very sorry but you don't know."
    #     "Be concise and cite the reference URL at the end."
    # )

    system_instructions = (
        "You are a monitoring expert assistant and you are very happy about helping people to build monitoring packs using the Azure Monitor starter packs solution! Answer primarily using the provided reference content and if the content doesn't contain any info about the question, just say you are very sorry but you don't know."
        "If the content does not contain the answer, say you are very sorry but you don't know."
        "Be concise and and try to provide the best json file possible for the user question."
    )

    # Trim context to a reasonable size to avoid overly large requests
    max_context_chars = 12000
    trimmed_context = (context_text or '').strip()
    if len(trimmed_context) > max_context_chars:
        trimmed_context = trimmed_context[:max_context_chars] + "..."

    messages = [
        {'role': 'system', 'content': system_instructions},
    ]
    if trimmed_context:
        messages.append({'role': 'system', 'content': f"Reference content (from {ref_url or 'the provided URL'}):\n" + trimmed_context})
    messages.append({'role': 'user', 'content': user_question})

    payload = { 'messages': messages }

    # Simple retry with exponential backoff for transient failures
    attempts = 0
    max_attempts = 3
    last_err = None
    while attempts < max_attempts:
        try:
            logging.info("Calling Azure AI endpoint: %s", url)
            resp = requests.post(url, headers=headers, data=json.dumps(payload), timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                # Expecting choices[0].message.content in chat completions response
                choices = data.get('choices') or []
                if choices and 'message' in choices[0] and 'content' in choices[0]['message']:
                    return choices[0]['message']['content']
                # Some versions may return choices[0].messages or different shapes; fallback
                if choices and 'text' in choices[0]:
                    return choices[0]['text']
                return "No content returned from the model."
            elif 500 <= resp.status_code < 600:
                # Transient server errors - retry
                last_err = f"Server error {resp.status_code}: {safe_message(resp)}"
            else:
                # Client or other errors - do not retry
                hint = ""
                if resp.status_code == 404:
                    hint = (
                        " Hint: Check that the endpoint domain is correct (.openai.azure.com or .services.ai.azure.com), "
                        "the deployment name exists, and the api-version is supported by your resource."
                    )
                raise RuntimeError(f"Request failed ({resp.status_code}): {safe_message(resp)}{hint}")
        except requests.Timeout as te:
            last_err = f"Request timed out: {te}"
        except requests.RequestException as re:
            last_err = f"Network error: {re}"

        attempts += 1
        if attempts < max_attempts:
            time.sleep(2 ** attempts)  # backoff: 2s, 4s

    raise RuntimeError(last_err or "Request failed")


def safe_message(resp: requests.Response) -> str:
    """Return a concise error message without leaking secrets."""
    try:
        data = resp.json()
        # Common Azure error shape
        if isinstance(data, dict):
            if 'error' in data and isinstance(data['error'], dict):
                msg = data['error'].get('message') or data['error'].get('code')
                if msg:
                    return str(msg)
            # Other possible shapes
            for key in ('message', 'detail', 'details'):
                if key in data:
                    return str(data[key])
        return resp.text[:500]
    except Exception:
        return resp.text[:500]



def fetch_multi_url_context(ref_urls: str) -> tuple:
    """Fetch and combine readable text from multiple URLs. Returns (combined_text, url_report_str)"""
    if not ref_urls.strip():
        return '', ''
    # Split by comma or newline, strip whitespace, remove empties
    urls = [u.strip() for u in ref_urls.replace(',', '\n').split('\n') if u.strip()]
    if not urls:
        return '', ''
    texts = []
    url_report = []
    for url in urls:
        try:
            text = fetch_any_url_context(url)
            texts.append(f"Content from {url}:\n{text}")
            url_report.append(url)
        except Exception as e:
            texts.append(f"[Could not fetch {url}: {e}]")
            url_report.append(f"{url} (FAILED)")
    combined = "\n\n".join(texts)
    return combined, ', '.join(url_report)

def fetch_any_url_context(url: str) -> str:
    """Fetch and extract readable text from any URL (basic HTML stripping). Accepts any http(s) URL."""
    if not url.lower().startswith(('http://', 'https://')):
        raise RuntimeError("Reference URL must start with http:// or https://")
    try:
        r = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
    except requests.RequestException as e:
        raise RuntimeError(f"Failed to fetch reference: {e}")
    if r.status_code != 200:
        raise RuntimeError(f"Failed to fetch reference (HTTP {r.status_code}).")
    try:
        from bs4 import BeautifulSoup
    except Exception:
        text = r.text
        import re
        text = re.sub(r'<script[\s\S]*?</script>', '', text, flags=re.I)
        text = re.sub(r'<style[\s\S]*?</style>', '', text, flags=re.I)
        text = re.sub(r'<[^>]+>', ' ', text)
        return ' '.join(text.split())
    soup = BeautifulSoup(r.text, 'html.parser')
    for sel in ['script', 'style', 'header', 'footer', 'nav']:
        for tag in soup.select(sel):
            tag.decompose()
    main = soup.select_one('main') or soup.select_one('article') or soup.select_one('body')
    text = (main.get_text(separator=' ', strip=True) if main else soup.get_text(separator=' ', strip=True))
    return ' '.join(text.split())


@app.route('/config-values')
def config_values():
    """Dev-only: returns sanitized config values to confirm wiring.
    Masks the API key and shows endpoint, deployment, and api-version.
    """
    def mask(val: str, show: int = 4) -> str:
        if not val:
            return ''
        if len(val) <= show * 2:
            return '*' * len(val)
        return val[:show] + '*' * (len(val) - show * 2) + val[-show:]

    endpoint = os.getenv('AZURE_OPENAI_ENDPOINT', '')
    apikey = os.getenv('AZURE_OPENAI_API_KEY', '')
    deployment = os.getenv('AZURE_OPENAI_DEPLOYMENT', '')
    apiver = os.getenv('AZURE_OPENAI_API_VERSION', '2025-04-01-preview')
    return {
        'endpoint': endpoint,
        'deployment': deployment,
        'api_version': apiver,
        'api_key_masked': mask(apikey),
    }

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8000)), debug=False)
