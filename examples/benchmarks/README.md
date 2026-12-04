# Benchmarks

## Needle in a haystack · GPT-4 128K

Can the model retrieve one fact from a long prompt? The dashed line shows the worst observed needle position, not just the average.

![GPT-4 128K retrieval by context length: the worst-depth score first drops to 3 at 73,571 tokens, recovers at 91,714, and ends at 1. The mean ends at 7.1.](niah.gpt-4-128k.svg)

- **64,500 tokens:** every tested depth still scored 10/10.
- **73,571 → 91,714:** first dip (3/10 at 14% depth), then a return to 10/10 at every depth.
- **128,000:** mean 7.1/10; worst 1/10. Six of 15 depths scored below 10.

[Full TSV](niah.gpt-4-128k.tsv) · [Published run](https://raw.githubusercontent.com/gkamradt/needle-in-a-haystack/021385d68d3202e37893e9d3cd29011c569abe30/original_results/OpenAI_Original_Results/OpenAI_OriginalResults.json) · November 8, 2023. Lines connect measured points; they do not predict scores between them.

## RULER · Llama 3.1 8B Instruct

**87.4% at 32,768 → 84.7% at 65,536 → 77.0% at 131,072 tokens.** The last tested length above the benchmark’s 85.6% cutoff was 32,768, despite a claimed 131,072-token window.

[Full TSV](ruler.llama-3.1-8b-instruct.tsv) · [Published results](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/README.md#results)

These are reference runs, not the limits or performance of any particular served route.
