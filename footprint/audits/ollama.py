import json
from http.client import HTTPConnection, HTTPException
from threading import Lock


QWEN_MODEL = "qwen3.5:4b"
CISCO_MODEL = "hf.co/fdtn-ai/Foundation-Sec-1.1-8B-Instruct-Q4_K_M-GGUF:Q4_K_M"
MODEL_LOCK = Lock()


def _generate(model, prompt, schema, timeout):
    # A concurrent audit can use the fallback while this process is using Ollama.
    if not MODEL_LOCK.acquire(blocking=False):
        return None
    connection = HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        body = {
            "model": model,
            "prompt": prompt,
            "format": schema,
            "stream": False,
            "keep_alive": 0,
            "options": {"temperature": 0, "num_ctx": 2048, "num_predict": 128},
        }
        if model == QWEN_MODEL:
            body["think"] = False
        connection.request("POST", "/api/generate", json.dumps(body), {"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                return None
            payload = json.loads(response.read(16384))
        if isinstance(payload, dict) and payload.get("done") is True:
            return json.loads(payload.get("response", ""))
    except (OSError, HTTPException, ValueError, TypeError, RecursionError):
        return None
    finally:
        connection.close()
        MODEL_LOCK.release()
    return None


def request_audit():
    approved_request = {"action": "run_audit"}
    schema = {
        "type": "object",
        "properties": {"action": {"type": "string", "enum": ["run_audit"]}},
        "required": ["action"],
        "additionalProperties": False,
    }
    result = _generate(
        QWEN_MODEL,
        'The user clicked Run check. Request the approved audit by returning {"action":"run_audit"}.',
        schema,
        timeout=90,
    )
    return result == approved_request


def rank_advice(summary, advice_ids):
    schema = {
        "type": "object",
        "properties": {"order": {
            "type": "array",
            "items": {"type": "string", "enum": advice_ids},
            "minItems": len(advice_ids),
            "maxItems": len(advice_ids),
        }},
        "required": ["order"],
        "additionalProperties": False,
    }
    result = _generate(
        CISCO_MODEL,
        "Rank these actions from most to least urgent for this privacy audit. "
        "Return every action ID exactly once in the order array. "
        f"Summary: {json.dumps(summary)}. Action IDs: {json.dumps(advice_ids)}.",
        schema,
        timeout=90,
    )
    if not isinstance(result, dict) or result.keys() != {"order"}:
        return []
    order = result["order"]
    if not isinstance(order, list) or not all(isinstance(item, str) for item in order):
        return []
    return order if len(order) == len(advice_ids) and set(order) == set(advice_ids) else []
