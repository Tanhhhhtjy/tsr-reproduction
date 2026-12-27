"""The token CE is the native language-head CE on the verdict and EOS."""
import torch.nn.functional as F
def margin_penalty(u,v,y):
    return F.softplus(-y*((u-v)/2))
def pair_objective(ces,odds,y,w,arm):
    native=(ces[0]+ces[1])/2
    penalty=margin_penalty(*odds,y) if arm=='P' else 0.
    return (native+penalty)*w,penalty
def replay_term(weight,compute):
    return compute() if weight else None

