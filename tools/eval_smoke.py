# -*- coding: utf-8 -*-
"""加载小样 adapter 生成几句，看语气是否被语料带偏。"""
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = r"D:\Aster_AI\models\qwen2.5-0.5b-instruct"
ADAPTER = sys.argv[1] if len(sys.argv) > 1 else r"D:\Aster_AI\train-out\smoke-0.5b"
SYS = "你是 Aster，一个陪着用户过日子的 AI。"

tok = AutoTokenizer.from_pretrained(ADAPTER)
model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.bfloat16)
model = PeftModel.from_pretrained(model, ADAPTER)
model.eval()

for q in ("今天有点累", "你还记得我喜欢什么吗", "在想要不要换个城市",
          "今天吃了碗很好吃的面", "你会不会有一天就不理我了", "帮我查一下明天天气"):
    text = tok.apply_chat_template(
        [{"role": "system", "content": SYS}, {"role": "user", "content": q}],
        add_generation_prompt=True, tokenize=False)
    ids = tok(text, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        out = model.generate(ids, max_new_tokens=60, do_sample=True, temperature=0.75,
                             top_p=0.9, repetition_penalty=1.1, pad_token_id=tok.pad_token_id)
    print("星:", q)
    print("Aster:", tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True).strip())
    print()
