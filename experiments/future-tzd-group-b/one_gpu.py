"""Initialize the one GPU selected by CUDA_VISIBLE_DEVICES and TSR_PHYSICAL_INDEX."""
import os


def prepare():
    uuid = os.environ["CUDA_VISIBLE_DEVICES"]
    physical = int(os.environ["TSR_PHYSICAL_INDEX"])
    assert uuid.startswith("GPU-") and "," not in uuid
    import torch
    assert torch.cuda.device_count() == 1
    props = torch.cuda.get_device_properties(0)
    if hasattr(props, "uuid"):
        assert str(props.uuid).lower().removeprefix("gpu-") == uuid[4:].lower()
    from vllm.platforms import cuda as vc
    # vLLM 0.6.4's NVML helper expects a numeric id, but CUDA is UUID-pinned.
    def ordinal(logical=0):
        if logical != 0:
            raise ValueError(logical)
        return physical
    vc.device_id_to_physical_device_id = ordinal
    torch.set_grad_enabled(False)
    print("Single visible GPU", physical, props.name, torch.__version__)
    return torch
