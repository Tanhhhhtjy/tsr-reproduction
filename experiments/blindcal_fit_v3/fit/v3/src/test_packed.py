import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import torch,jobs,packed,layout
from transformers import Qwen2Config,Qwen2ForCausalLM
def exercise():
    clear_devices();torch.manual_seed(1);torch.set_num_threads(1)
    cfg=Qwen2Config(vocab_size=48,hidden_size=64,intermediate_size=126,num_attention_heads=4,num_key_value_heads=2,num_hidden_layers=2,tie_word_embeddings=False,use_sliding_window=False)
    model=Qwen2ForCausalLM(cfg).eval()
    rows=[([4,35,9,6,7,0,0,20,8],[1,1,1,1,1,0,0,1,1]),([23,8,6,2],[1]*4),([14,0,0,0,18,0,3],[1,0,0,0,1,0,1])]
    errs=[]
    with torch.inference_mode():
        calls,x=packed.unmask_body(model,[(str(i),jobs.render(t,m,[]))for i,(t,m)in enumerate(rows)],6,True)
        for j in range(6):
            a=calls(x,j);b=torch.cat([model(input_ids=torch.tensor([t]),attention_mask=torch.tensor([m]),position_ids=torch.arange(len(t))[None]).logits[:,-1]for t,m in rows])
            errs.append((a-b).abs().max().item())
            assert torch.allclose(a,b,atol=3e-6)and torch.equal(a.argmax(-1),b.argmax(-1))
            x=a.argmax(-1)
            for (t,m),z in zip(rows,x.tolist()):t.append(z);m.append(1)
    assert not torch.cuda.is_initialized()
    print('CPU 3 examples x 6 rotary/incremental steps; absolute max error',max(errs))
if __name__=='__main__':exercise()
