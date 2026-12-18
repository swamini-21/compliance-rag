import anthropic
import torch
from dotenv import load_dotenv

load_dotenv()  # reads .env so ANTHROPIC_API_KEY is set for this run

print("torch", torch.__version__, "| CUDA available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))

client = anthropic.Anthropic()  # picks up ANTHROPIC_API_KEY automatically
response = client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=1000,
    output_config={"effort": "low"},
    messages=[{"role": "user", "content": "Reply with exactly: setup ok"}],
)
text = next(block.text for block in response.content if block.type == "text")
print("Claude says:", text)
print("stop reason:", response.stop_reason,
      "| tokens in/out:", response.usage.input_tokens, response.usage.output_tokens)