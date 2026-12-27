"""Pure joint correction, with native token CE computed by the caller."""
import torch.nn.functional as F
def consistency_correction(d12,d21,y):
    margin=(d12-d21)/2
    side=(d12+d21)/2
    return F.softplus(side.abs()-y*margin)-F.softplus(-y*margin)
