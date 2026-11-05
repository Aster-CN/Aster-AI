# train_aster.py —— 独立训练脚本，固定输出 aster_gguf/
import os, sys

BASE_MODEL = os.environ.get("ASTER_BASE", "Qwen/Qwen2.5-0.5B-Instruct")
DATA_PATH = "training_data.jsonl"
GGUF_DIR = "aster_gguf"
LORA_DIR = "aster_lora"
MAX_SEQ = int(os.environ.get("ASTER_MAX_SEQ", "1024"))

def main():
    if not os.path.exists(DATA_PATH):
        print(f"❌ 找不到 {DATA_PATH}，先在 agent_gui 里 /导出训练集"); sys.exit(1)

    from unsloth import FastLanguageModel
    from datasets import load_dataset
    from trl import SFTTrainer, SFTConfig

    print(f"🧠 底座: {BASE_MODEL}")
    print(f"📄 数据: {DATA_PATH}")
    print(f"📏 MaxSeq: {MAX_SEQ}")

    model, tok = FastLanguageModel.from_pretrained(
        BASE_MODEL, max_seq_length=MAX_SEQ, load_in_4bit=True, dtype=None)
    model = FastLanguageModel.get_peft_model(
        model, r=8, lora_alpha=16,
        target_modules=["q_proj", "v_proj"],
        lora_dropout=0.05, bias="none",
        use_gradient_checkpointing="unsloth", random_state=3407)

    ds = load_dataset("json", data_files=DATA_PATH, split="train")
    def fmt(ex):
        return {"text": tok.apply_chat_template(ex["messages"], tokenize=False, add_generation_prompt=False)}
    ds = ds.map(fmt, batched=True)
    print(f"📊 样本数: {len(ds)}")

    trainer = SFTTrainer(
        model=model, tokenizer=tok, train_dataset=ds,
        args=SFTConfig(output_dir=LORA_DIR, num_train_epochs=1,
                       per_device_train_batch_size=1, gradient_accumulation_steps=16,
                       learning_rate=2e-4, logging_steps=10, save_strategy="epoch",
                       dataset_text_field="text", max_seq_length=MAX_SEQ))
    trainer.train()
    model.save_pretrained(LORA_DIR); tok.save_pretrained(LORA_DIR)
    model.save_pretrained_gguf(GGUF_DIR, tok, quantization_method="q4_k_m")
    print(f"✅ 完成，GGUF 在 {GGUF_DIR}/")
    print(f"下一步：cd {GGUF_DIR} && ollama create aster-next -f Modelfile")

if __name__ == "__main__":
    main()