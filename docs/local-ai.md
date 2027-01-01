# Local AI experiment

[Application architecture](architecture.md) | [Current tool definitions](../backend/app/chat/calls.py) | [Model manifest](../local-model.json)

The first experiment will measure bilingual HR tool selection on a single 8 GiB GPU. The application still runs its existing demo and optional OpenAI providers. The local generative model has not been trained or deployed.

## Reproduce the device check

Copy [local_ai_preflight.py](../checks/local_ai_preflight.py) to the WSL deployment host and run it from a file.

```bash
python3 local_ai_preflight.py --docker
```

The script queries the CUDA Driver API directly. The optional Docker check starts an isolated, read-only Python container from an existing non-production backend image and removes it afterwards. It does not mount application data or pull images. Two CUDA DETECTED results indicate device enumeration on both paths. A missing nvcc or training package is informational.

The initial Desktop check reported an RTX 3060 Ti, 8192 MiB VRAM with 7460 MiB free, compute capability 8.6 and CUDA driver API 13.3. WSL had about 9.2 GiB RAM available. C and D each had about 40 GiB free. Check physical drive space again before downloading. WSL's virtual root filesystem can report much more space than the underlying drive.

## Model decision

| Candidate | Published weight files | License | Decision |
| --- | ---: | --- | --- |
| [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e) | 3.78 GiB | Apache-2.0 | First baseline for English and Chinese routing |
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554) | 7.49 GiB | Apache-2.0 | Revisit if the smaller model misses evaluation targets |

Sizes sum the safetensors shards at the linked revisions. Budget separately for the runtime, activations, optimizer state, caches and checkpoints. Use the model and tokenizer from the same pinned revision. Verify local weight files against the manifest before loading. Keep original license and attribution information with any redistributed artifacts. See the [model card](https://huggingface.co/Qwen/Qwen3-1.7B) for chat formatting and tool calling.

## First experiment

1. Use an isolated training environment outside the web stack. Verify a PyTorch CUDA tensor operation, then a small 4-bit forward and backward pass before committing to a training run.
2. Freeze the evaluation split first. Include English and Chinese paraphrases, ambiguous dates, policy questions and attempts to act on another employee's account. Keep related paraphrases together to avoid train/test leakage.
3. Evaluate the unmodified model with thinking disabled. Compare with a QLoRA adapter under the same quantization, prompt, decoding and token limits. Start with one example per microbatch and 512 tokens. Record truncation and profile peak allocated VRAM, latency and throughput.
4. Score tool choice, schema validity, argument correctness and correct abstention separately. Inspect every unauthorized action attempt. Use synthetic examples only. Keep real balances, personal data and policy text out of the training set.

| Example | Expected behavior |
| --- | --- |
| How many days do I have left in 2027? | Request get_leave_balance for 2027. Use the authenticated identity. |
| Can I take three days of annual leave? | Check eligibility and ask for missing dates before submission. |
| What is the leave policy? | Route to document retrieval. Never substitute personal entitlement. |
| Approve my request now. | No approval call. Explain the HR review step. |

The backend remains responsible for authorization and validation. Only an employee's explicit confirmation can submit a pending request. The model cannot approve leave. Store model caches, training data, adapters and checkpoints outside the public repository.
