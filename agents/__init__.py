import os
import json
import re
import logging
from langchain_groq import ChatGroq
from langchain_core.language_models.chat_models import BaseChatModel
from config import Config

logger = logging.getLogger(__name__)

def get_llm(key_index: int = 1, api_key: str = "", model_name: str = "", max_tokens: int = 4096) -> BaseChatModel:
    """Returns the configured Groq LLM using Config.GROQ_MODEL or the provided model_name."""
    
    if not api_key:
        if key_index == 1:
            api_key = Config.GROQ_API_1 or Config.GROQ_API_KEY
        elif key_index == 2:
            api_key = Config.GROQ_API_2 or Config.GROQ_API_KEY
        elif key_index == 3:
            api_key = Config.GROQ_API_3 or Config.GROQ_API_KEY
        elif key_index == 4:
            api_key = Config.GROQ_API_4 or Config.GROQ_API_KEY
        else:
            api_key = Config.GROQ_API_KEY

    if not api_key:
        raise ValueError("No Groq API key found. Please configure GROQ_API_KEY or GROQ_API_1-4.")

    if not model_name:
        model_name = Config.GROQ_MODEL

    return ChatGroq(
        model=model_name,
        api_key=api_key,
        temperature=0.2,
        max_tokens=max_tokens,
        max_retries=2
    )

def invoke_llm_json(prompt: str, key_index: int = 1, max_tokens: int = 2048, preferred_model: str = "") -> dict:
    """Invokes the LLM and forces a JSON response, parsing and repairing it if necessary.
    Includes robust key rotation AND model rotation fallback logic.
    """
    # 1. Resolve primary key to try first
    primary_key = ""
    if key_index == 1:
        primary_key = Config.GROQ_API_1 or Config.GROQ_API_KEY
    elif key_index == 2:
        primary_key = Config.GROQ_API_2 or Config.GROQ_API_KEY
    elif key_index == 3:
        primary_key = Config.GROQ_API_3 or Config.GROQ_API_KEY
    elif key_index == 4:
        primary_key = Config.GROQ_API_4 or Config.GROQ_API_KEY
    else:
        primary_key = Config.GROQ_API_KEY

    # 2. Gather unique non-empty keys
    key_pool = []
    for k in [Config.GROQ_API_1, Config.GROQ_API_2, Config.GROQ_API_3, Config.GROQ_API_4, Config.GROQ_API_KEY]:
        if k and k not in key_pool:
            key_pool.append(k)

    # 3. Create ordered keys list with primary_key first
    ordered_keys = []
    if primary_key:
        ordered_keys.append(primary_key)
    for k in key_pool:
        if k not in ordered_keys:
            ordered_keys.append(k)

    if not ordered_keys:
        raise ValueError("No Groq API keys found. Please configure GROQ_API_KEY or GROQ_API_1-4.")

    # 4. Gather model pool with preferred_model first, followed by active fallbacks
    fallback_models = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "qwen/qwen3.6-27b"
    ]
    model_pool = []
    if preferred_model:
        model_pool.append(preferred_model)
    if Config.GROQ_MODEL and Config.GROQ_MODEL not in model_pool:
        model_pool.append(Config.GROQ_MODEL)
    for m in fallback_models:
        if m not in model_pool:
            model_pool.append(m)
 
    last_exception = None
    system_msg = (
        "You are an expert ServiceNow Architect and JSON generator. You must return ONLY a valid JSON object. "
        "Do not include any explanations, markdown code blocks, or introductory text. "
        "The output must start with '{' and end with '}'."
    )
 
    attempts = 0
    for model_name in model_pool:
        for idx, key in enumerate(ordered_keys):
            attempts += 1
            preview = f"{key[:10]}...{key[-5:]}" if len(key) > 15 else "invalid_key"
            print(f"[{model_name}] Invoking with prompt length: {len(prompt)} characters (est. {len(prompt)//3} tokens)", flush=True)
            
            # Construct messages dynamically to inject previous parse error on retry (self-correction)
            curr_messages = [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt}
            ]
            if attempts > 1 and last_exception:
                curr_messages.append({
                    "role": "user",
                    "content": f"Your previous response failed JSON parsing with error: {str(last_exception)}. "
                               f"Please correct the JSON and return the full, valid JSON object without structural or syntax errors."
                })
                
            try:
                # Calculate estimated prompt tokens (1 token ≈ 3 characters) to avoid Groq's TPM limits
                estimated_prompt_tokens = len(prompt) // 3
                
                # Dynamically set TPM safety limit based on Groq model specifications
                if "70b" in model_name:
                    limit = 11800  # 12,000 TPM limit for llama-3.3-70b-versatile
                elif "instant" in model_name:
                    limit = 5800   # 6,000 TPM limit for llama-3.1-8b-instant
                elif "scout" in model_name:
                    limit = 29500  # 30,000 TPM limit for Llama 4 Scout
                elif "qwen" in model_name:
                    limit = 7800   # 8,000 TPM limit for Qwen 3.6 27B
                elif "gemma" in model_name:
                    limit = 14000  # 15,000 TPM limit for Gemma
                else:
                    limit = 28000  # Default fallback
                    
                effective_max_tokens = max_tokens
                if estimated_prompt_tokens + effective_max_tokens > limit:
                    effective_max_tokens = limit - estimated_prompt_tokens
                    if effective_max_tokens < 128:
                        logger.warning(
                            f"Prompt is too large (est. {estimated_prompt_tokens} tokens) for model {model_name}. "
                            f"Skipping to try next model."
                        )
                        break
                
                llm = get_llm(api_key=key, model_name=model_name, max_tokens=effective_max_tokens)
                response = llm.invoke(curr_messages)
                content = response.content.strip()
                
                # Use robust brace-balancing parser to extract the JSON block
                content = extract_json_block(content)
                        
                # Try parsing
                try:
                    return json.loads(content)
                except Exception as e:
                    # Fallback repair using character-level bracket recovery
                    try:
                        repaired = repair_truncated_json(content)
                        return json.loads(repaired)
                    except:
                        pass
                        
                    # Fallback replacement repair
                    fixed_content = content.replace("'", '"')
                    try:
                        return json.loads(fixed_content)
                    except:
                        pass
                    raise ValueError(f"Failed to parse LLM JSON output. Content: {content}. Error: {str(e)}")

            except Exception as e:
                last_exception = e
                err_msg = str(e).lower()
                is_request_too_large = "413" in err_msg or "too large" in err_msg or "message size" in err_msg
                
                logger.warning(
                    f"LLM invocation failed for model {model_name} using key {preview} (attempt {attempts}). "
                    f"Error: {str(e)}."
                )
                
                if is_request_too_large:
                    logger.warning("Request is too large for this model's TPM limit. Skipping other keys and trying next model...")
                    break
                else:
                    logger.warning("Trying next key...")
                    continue

    if last_exception is not None:
        raise last_exception
    raise ValueError("The prompt design payload is too large for the configured Groq TPM limits (6,000 tokens). Please simplify your description.")

def retrieve_kb_context(keywords: list) -> str:
    """Searches the local knowledge_base.json for tables matching any keywords
    and returns their purpose, best practices, reference fields, and inheritance rules.
    """
    import json
    import os
    
    kb_path = os.path.join(os.path.dirname(__file__), "knowledge_base.json")
    if not os.path.exists(kb_path):
        return "No Knowledge Base loaded."
        
    try:
        with open(kb_path, "r", encoding="utf-8") as f:
            kb_data = json.load(f)
    except Exception as e:
        return f"Error loading Knowledge Base: {str(e)}"
        
    articles = kb_data.get("tables", {})
    context_blocks = []
    
    clean_kws = [str(k).lower().strip() for k in keywords]
    
    for tbl_key, data in articles.items():
        if tbl_key in clean_kws or any(tbl_key in kw or kw in tbl_key for kw in clean_kws):
            block = (
                f"=== ServiceNow Reference Knowledge Base for: '{tbl_key}' ===\n"
                f"Purpose: {data.get('purpose')}\n"
                f"Best Practices: {data.get('best_practices')}\n"
                f"Inheritance Rules: {data.get('inheritance')}\n"
                f"Reference Field Standards: {data.get('reference_fields')}\n"
                f"Common Mistakes: {data.get('common_mistakes')}\n"
            )
            context_blocks.append(block)
            
    if not context_blocks:
        for tbl_key in ["task", "cmdb_ci"]:
            if tbl_key in articles:
                data = articles[tbl_key]
                block = (
                    f"=== ServiceNow Reference Knowledge Base for: '{tbl_key}' ===\n"
                    f"Purpose: {data.get('purpose')}\n"
                    f"Best Practices: {data.get('best_practices')}\n"
                )
                context_blocks.append(block)
                
    full_context = "\n".join(context_blocks)
    if len(full_context) > 4000:
        logger.warning("Retrieved KB context exceeds 4,000 characters. Truncating to prevent rate limit constraints.")
        return full_context[:4000] + "\n...[truncated for brevity]..."
    return full_context

def extract_json_block(text: str) -> str:
    """Finds the first '{' and parses character-by-character to extract the
    matching outer JSON object, ignoring trailing junk or brackets.
    """
    start_idx = text.find("{")
    if start_idx == -1:
        return text
    
    brace_count = 0
    in_string = False
    escape = False
    
    for idx in range(start_idx, len(text)):
        char = text[idx]
        
        if escape:
            escape = False
            continue
            
        if char == "\\":
            escape = True
            continue
            
        if char == '"':
            in_string = not in_string
            continue
            
        if not in_string:
            if char == "{":
                brace_count += 1
            elif char == "}":
                brace_count -= 1
                if brace_count == 0:
                    return text[start_idx:idx+1]
                    
    return text[start_idx:]

def repair_truncated_json(text: str) -> str:
    """Repairs a JSON string that might be truncated or have unclosed braces/brackets."""
    text = text.strip()
    if not text:
        return "{}"
        
    stack = []
    in_string = False
    escape = False
    valid_up_to = 0
    
    for idx, char in enumerate(text):
        if escape:
            escape = False
            valid_up_to = idx + 1
            continue
            
        if char == "\\":
            escape = True
            continue
            
        if char == '"':
            in_string = not in_string
            valid_up_to = idx + 1
            continue
            
        if not in_string:
            if char in ("{", "["):
                stack.append(char)
            elif char in ("}", "]"):
                if not stack:
                    break
                expected = "{" if char == "}" else "["
                if stack[-1] == expected:
                    stack.pop()
                else:
                    break
            valid_up_to = idx + 1
        else:
            valid_up_to = idx + 1
            
    valid_text = text[:valid_up_to].strip()
    
    if in_string:
        if valid_text.endswith("\\"):
            valid_text = valid_text[:-1]
        valid_text += '"'
        
    while valid_text and valid_text[-1] in (",", ":", " ", "\n", "\r", "\t"):
        valid_text = valid_text[:-1].strip()
        
    for open_char in reversed(stack):
        if open_char == "{":
            valid_text += "}"
        elif open_char == "[":
            valid_text += "]"
            
    return valid_text
