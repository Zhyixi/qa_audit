from langchain_openai import ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
import pandas as pd
import numpy as np
import json
from sentence_transformers import SentenceTransformer, CrossEncoder
import os
from typing import List, Tuple, TypedDict
import tqdm
import pandas as pd
import numpy as np
import pandas as pd
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

sts_model_name = 'cross-encoder/stsb-roberta-large'
sts_model = CrossEncoder(sts_model_name)
embedding_model_name = "BAAI/bge-m3"
embedding_model = SentenceTransformer(embedding_model_name)
dataset_name = "sentence-transformers/stsb"
SIMILARITY_THRESHOLD = 0.6
# --- 1. 初始化設定與模型 ---
if 0:
    service_url = "http://10.129.128.71:8080/v1"
    model_id = "huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5"
    llm = ChatOpenAI(
            model=model_id,
            temperature=0,
            max_tokens=2048,
            timeout=None,
            max_retries=2,
            api_key="EMPTY",
            base_url=service_url)
else:
    service_url = "http://10.110.209.15:11434/v1"
    model_id = "gpt-oss:120b"
    llm = ChatOpenAI(
            model=model_id,
            temperature=0.3,
            max_tokens=2048,
            timeout=None,
            max_retries=2,
            api_key="EMPTY",
            base_url=service_url)

test_message = [HumanMessage(content="你好, 這是測試訊息")]
test_response = llm.invoke(test_message)
print(test_response.content)


# --- 2. 檔案處理函數 ---
def get_all_file_absolute_paths(directory_path: str) -> List[str]:
    """遞迴掃描目錄取得所有檔案絕對路徑"""
    file_list = []
    for root, _, files in os.walk(directory_path):
        for file in files:
            full_path = os.path.join(root, file)
            absolute_path = os.path.abspath(full_path)
            file_list.append(absolute_path)
    return file_list

def combine_files_to_dataframe(paths: List[str]) -> pd.DataFrame:
    all_dfs = []
    for path in tqdm.tqdm(paths, desc="Reading and combining files"):
        try:
            df = pd.read_excel(path)
            df.reset_index(inplace=True, drop=True)
            filename = os.path.basename(path)
            df['source_file_path'] = filename
            df["source_index"] = df.index+1
            df['Audit Finding'] = df['Audit Finding'].astype(str).str.strip()
            df = df[df['Audit Finding'] != ""]
            df = df[df['Audit Finding'] != "nan"]
            df = df.drop_duplicates(subset=['Audit Finding'])
            all_dfs.append(df)
        except Exception as e:
            print(f"❌ Error reading file {path}: {e}")
            pass
    if all_dfs:
        combined_df = pd.concat(all_dfs, ignore_index=True)
        return combined_df
    return pd.DataFrame()


if __name__ == "__main__":
    # 設定讀取目錄
    directory_to_scan = "pcr_system/pcr_file/samples/" 
    
    # 讀取檔案
    paths = get_all_file_absolute_paths(directory_to_scan)
    if not paths:
        print("No files found!")
    else:
        large_combined_df = combine_files_to_dataframe(paths)
        print(f"Combined DataFrame shape: {large_combined_df.shape}")
        if not large_combined_df.empty:
            
            # --- LangGraph setup ---

            class Entity(BaseModel):
                """An entity with a subject and its corresponding behavior."""
                subject: str = Field(description="The subject of the action.")
                behavior: str = Field(description="The behavior or action of the subject.")

            class Entities(BaseModel):
                """A list of entities."""
                entities: List[Entity] = Field(description="A list of extracted entities.")

            class GraphState(TypedDict):
                """
                Represents the state of our graph.

                Attributes:
                    text: The input text.
                    entities: The extracted entities.
                """
                text: str
                entities: List[dict]

            def extract_entities_node(state: GraphState):
                """
                Extracts entities from the text. If the text is too long, it's split into
                non-overlapping chunks, and entities are extracted from each chunk.
                """
                print("\n---EXTRACTING ENTITIES---")
                # A conservative character limit to decide when to split.
                # This is a proxy for the model's token limit.
                CHUNK_SIZE_LIMIT = 4000 
                text_content = state["text"]
                # 1. Check if text is long enough to require splitting
                if len(text_content) < CHUNK_SIZE_LIMIT:
                    try:
                        structured_llm = llm.with_structured_output(Entities)
                        messages = [
                            SystemMessage(content="You are an entity extractor. Your task is to identify and extract entities from the given text. An entity consists of a subject and its behavior. Respond with a list of JSON objects, where each object has a 'subject' and a 'behavior' key."),
                            HumanMessage(content=text_content),
                        ]
                        response = structured_llm.invoke(messages)
                        print(f"LLM Response: {response}")
                        # The output of with_structured_output is the Pydantic model itself
                        return {"entities": [entity.dict() for entity in response.entities]}
                    except Exception as e:
                        print(f"Error processing short text: {e}")
                        return {"entities": []}

                # 2. Text is long, split into chunks and process each
                text_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=CHUNK_SIZE_LIMIT,
                    chunk_overlap=0 # As per user request
                )
                chunks = text_splitter.split_text(text_content)
                print(f"Split into {len(chunks)} chunks.")

                all_entities = []
                structured_llm = llm.with_structured_output(Entities)
                
                for i, chunk in enumerate(chunks):
                    print(f"--- Processing chunk {i+1}/{len(chunks)} ---")
                    try:
                        messages = [
                            SystemMessage(content="You are an entity extractor. Your task is to identify and extract entities from the given text. An entity consists of a subject and its behavior. Respond with a list of JSON objects, where each object has a 'subject' and a 'behavior' key."),
                            HumanMessage(content=chunk),
                        ]
                        response = structured_llm.invoke(messages)
                        chunk_entities = response.entities
                        print(f"Chunk entities: {chunk_entities}")
                        if chunk_entities:
                            all_entities.extend(chunk_entities)
                    except Exception as e:
                        print(f"❌ Error processing chunk {i+1}: {e}")
                        # Continue to the next chunk
                        pass 

                # 3. Combine and deduplicate results
                if not all_entities:
                    return {"entities": []}
                
                # Deduplicate based on the tuple of (subject, behavior)
                unique_entities_tup = list(set([(e.subject, e.behavior) for e in all_entities]))
                
                # Convert tuples back to dicts for the state
                unique_entities_dicts = [{"subject": s, "behavior": b} for s, b in unique_entities_tup]

                print(f"Total unique entities from all chunks: {unique_entities_dicts}")
                
                return {"entities": unique_entities_dicts}

            workflow = StateGraph(GraphState)
            workflow.add_node("extract", extract_entities_node)
            workflow.set_entry_point("extract")
            workflow.add_edge("extract", END)
            app = workflow.compile()
            # --- Process DataFrame ---
            results_list = []
            N = len(large_combined_df)
            progress_bar = tqdm.tqdm(total=N, desc="Processing files")
            for idx, row in large_combined_df.iterrows():
                input_content = row["Audit Finding"]
                source_file = row['source_file_path']
                source_index = row['source_index']
                progress_bar.update(1)
                try:
                    result = app.invoke({"text": input_content})
                    entities = result.get('entities', [])
                    print(f"Extracted Entities: {entities}")
                    if entities:
                        for entity in entities:
                            results_list.append({
                                'SourceFile': source_file,
                                'SourceIndex': source_index,
                                'InputContent': input_content,
                                'Subject': entity['subject'],
                                'Behavior': entity['behavior']
                            })
                except Exception as e:
                    results_list.append({
                                'SourceFile': source_file,
                                'SourceIndex': source_index,
                                'InputContent': input_content,
                                'Subject': str(e),
                                'Behavior': ''
                            })
                    continue
            # --- Save results to Excel ---
            if results_list:
                print("\n--- Saving results to Excel ---")
                results_df = pd.DataFrame(results_list)

                # --- Deduplicate entities ---
                print(f"Found {results_df.shape[0]} entities in total.")
                results_df.drop_duplicates(subset=['Subject', 'Behavior'], keep='first', inplace=True)
                print(f"After deduplication, {results_df.shape[0]} unique entities will be saved.")

                output_filename = "pcr_system/pcr_result/entity_extraction_results.xlsx"
                results_df.to_excel(output_filename, index=False)
                print(f"✅ Results saved to {output_filename}")
            else:
                print("\n--- No entities were extracted to save. ---")