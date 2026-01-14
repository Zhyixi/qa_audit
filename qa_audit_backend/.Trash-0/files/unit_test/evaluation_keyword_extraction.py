import sys
sys.path.extend(['.', '..'])

from utils import extract_deepseek_outpus
sys.path.extend(['.'])
import datetime
import httpx
import pandas as pd
from  containers import Container
import json
import tqdm
def parse_text_to_dict(text: str) -> dict:
    result = {}
    for line in text.strip().split('\n'):
        if ':' in line:
            key, value = line.split(':', 1)
            result[key.strip()] = value.strip()
    return result


# 1. 建立 MCP server 實例
container = Container()
dpm_tb_repo = container.dpm_table_manager_repository()
llm = container.llm()

quert_str = f"""SELECT api_name, input_params, output_result FROM dpm_api_logs rl"""
dpm_log_raw = dpm_tb_repo.execute_raw_sql(quert_str)
dpm_log_raw = dpm_log_raw[dpm_log_raw["api_name"]=="/v1/dpm/tagging/"]

results_df = {"x":[], 'y':[], 'y_predict':[], 'score':[]}
progress_bar = tqdm.tqdm(desc="evaluating...", total=len(dpm_log_raw))
for idx, row in dpm_log_raw.iterrows():
    try:
        input_content = json.loads(row['input_params'])["inputContent"]
        output_result = row['output_result']['response']
        answer_dict = parse_text_to_dict(output_result)
        answer_lst = [v for k, v in answer_dict.items()]
        
        tag_dict = {
            '外观':['机种','站别','部位','具体问题','故障数量','可能的原因']
            ,'电测':['机种','站别','具体问题','故障数量','可能的原因']
            ,'人':['机种','站别','具体问题']
            ,'治具':['机种','站别','治具','具体问题']
            ,'设备':['机种','站别','设备','具体问题']
            ,'材料':['机种','站别','料名','料号','具体问题']
            ,'新产品':['机种','具体问题']
        }

        prompt = ChatPromptTemplate.from_messages([
            ("system", f"根据笔记本电脑故障的描述，标记list：{tag_dict[small_type]} 中的特定信息标签，中文json形式回答简洁一些，list中的每一项都要返回，未找到的为空"),
            ("user", "{input_content}")])
        
        
        data = llm.chat(f"請從用戶的查詢語句中挑選出關鍵字, 並用逗號分隔後輸出, 注意, 請只要輸出關鍵字即可\n 用戶:`{input_content}`")
        response = extract_deepseek_outpus(text = str(data))
        predict_lst = response.split(",")
        score = sum(p in answer_lst for p in predict_lst) / len(predict_lst)
        results_df['x'].append(input_content)
        results_df['y'].append(answer_lst)
        results_df['y_predict'].append(predict_lst)
        results_df['score'].append(score)
        pass
    except Exception as e:
        pass
    progress_bar.update(n=1)
    pass
progress_bar.close()
results_df = pd.DataFrame(results_df)
results_df.to_csv("keyword_extraction.csv")
print(results_df)
pass