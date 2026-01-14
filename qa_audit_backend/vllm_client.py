import openai 
import re 
 
class vllm_general_model():
    def __init__(self, api_key = "not-needed",
                 base_url = "http://10.109.35.10:8080/v1",
                 model_id="huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5",
                 *args, **kwargs):
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url)
        self.model_id = model_id

    def extract_think_outpus(self, text: str):
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
        return text
    
    def extract_json_block(self, text: str):
        # 移除 ```json 與 ``` 包裹的 markdown 區塊
        json_block = re.sub(r"```json\s*|\s*```", "", text.strip())
        return json_block
    
    def chat(self, usr_input:str, system_prompt:str, temperature=0.1,
                 max_tokens=1024, thinking=False):
        if thinking:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"{usr_input}"} #  
            ]
        else:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"{usr_input} /no_think"} #  
            ]
        try:
            response = self.client.chat.completions.create(
                model=self.model_id,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens)
        except Exception as e:
            pass
            raise AssertionError(f"{e}")
        raw_chat_response = response.choices[0].message.content.strip()
        chat_response = self.extract_think_outpus(raw_chat_response)
        return raw_chat_response, chat_response