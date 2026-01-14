import os
import sys
import re
sys.path.extend(['.', '..', '...'])
from strands import Agent
from strands_tools import current_time
from containers import Container

container = Container()
model_instance = container.openai_model()
# vLLM
agent_vllm = Agent(
              tools=[current_time],
              model=model_instance,
              system_prompt="你是一個說中文的中國人",
          )
agent_vllm("現在幾點？")