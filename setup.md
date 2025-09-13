# Simple Flask + Azure AI Foundry (Azure OpenAI) App

This app renders a form with a Question textarea, a Submit button, and a read-only Answer textarea. On submit, it calls an Azure AI Foundry (Azure OpenAI) chat completions endpoint and displays the response.

## Prerequisites
- Python 3.9+
- An Azure AI Foundry (Azure OpenAI) resource with a deployed model (if not using open AI, changes to the API calls will be required).

Once Azure Foundry is setup and model is deployed, find the model URL here along with the key:

![alt text](Docs/image.png)

If the application is running in Azure or another web service, please make sure to use a key management solution like Key Vault.

## Setup
1. Create a `.env` file based on `.env.example`:
```
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_DEPLOYMENT=<your-deployment-name>
# Optional (defaults to 2025-04-01-preview)
AZURE_OPENAI_API_VERSION=2025-04-01-preview
```
2. Install dependencies:
```
pip install -r requirements.txt
```
3. Run the app:
```
python app.py
```
Open http://127.0.0.1:5000 and submit a question.

## Notes
- For production, prefer Managed Identity or token-based auth and store secrets in Azure Key Vault.
- Endpoint can be either `https://<resource>.openai.azure.com` or `https://<resource>.services.ai.azure.com` depending on your setup.
