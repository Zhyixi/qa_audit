import re
import time
import pandas as pd
from unsloth import FastLanguageModel
from peft import PeftModel
import logging
# === 微調後模型載入 ===
def finetuned_model():
    start = time.time()
    model, tokenizer = FastLanguageModel.from_pretrained(
        "unsloth/Qwen3-4B-unsloth-bnb-4bit",
        load_in_4bit=True,
        use_gradient_checkpointing="unsloth",
    )
    peft_model_path = "/app/Router_LLM"
    model = PeftModel.from_pretrained(model, peft_model_path)
    end = time.time()
    print(f"✅ 模型載入完成，用時：{end - start:.2f} 秒")
    return model, tokenizer

# 推論函式
alpaca_prompt = """你是一位智能任務分派助手，會根據使用者的問題內容，自動判斷並選擇最適當的工具（代理人）來處理查詢。請嚴格遵守以下規則：

1. 請僅從下列工具中選擇一個作為回應：Others、PEFACA、SMT、Send_Message、None
2. 回應中只能包含**工具名稱本身**，不得包含任何說明、標點符號或額外文字
3. 若無法判斷應使用哪個工具，請選擇 None

### Input:
{0}
"""

# === 通用產生回應函式（含時間）===
def predict(model, tokenizer, input_text):
    prompt = alpaca_prompt.format(input_text)
    start = time.time()
    inputs = tokenizer([prompt], return_tensors="pt").to(model.device)
    outputs = model.generate(**inputs, max_new_tokens=128)
    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)
    end = time.time()
    

    # 擷取 Response 後的內容
    parts = re.split(r"### Response:\s*", decoded)
    logging.ingo(f"推薦工具完成, 用時：{end - start:.2f} 秒")
    return parts[1].strip() if len(parts) > 1 else "None"



# === 主程式 ===
if __name__ == "__main__":
    total_start = time.time()
    input_text = "從8月1日到8月5日，4A20這個代碼在基板修護的資料是什麼？"
    # 載入模型
    finetune_model, finetune_tokenizer = finetuned_model()
    tool = predict(finetune_model, finetune_tokenizer, input_text)
    total_end = time.time()
    print(f"\n🔧 推薦工具：{tool}")
    print(f"✅ 總執行時間：{total_end - total_start:.2f} 秒")