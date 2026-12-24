"""Size negotiation for det_10g. Importable also by the Qt error handlers."""

class DetectionSizeError(RuntimeError):
    pass


def size_error(exc):
    message = str(exc).lower()
    return isinstance(exc, DetectionSizeError) or any(part in message for part in (
        "invalid dimensions for output", "invalid dimensions for input",
        "shape mismatch for output", "output shape mismatch",
        "output buffer shape", "ortvalue shape verification failed",
        "detector output shape",
    ))


def compatible_detect(session, requested, detect):
    """Retry only an incompatible shape, once, and only for this session."""
    size = 640 if getattr(session, "_yadi_needs_640", False) else int(requested)
    try:
        return detect(size)
    except Exception as exc:
        if size == 640 or not size_error(exc):
            raise
        print(f"[Yadi] detector {size} output incompatible, retrying 640: {exc}", flush=True)
    result = detect(640)
    session._yadi_needs_640 = True
    return result


def detection_message(error):
    text = str(error).lower()
    if size_error(error):
        return "检测尺寸不兼容，请在设置中选择 640"
    if any(s in text for s in ("out of memory", "failed to allocate", "cuda_error_out_of_memory",
                              "cudnn_status_alloc_failed", "bad allocation")):
        return "显存不足，请关闭占用显卡的程序后重试"
    if any(s in text for s in ("no such file", "doesn't exist", "file doesn't exist",
                              "cannot find the file", "not found", "系统找不到指定的文件")):
        return "模型或组件缺失，请检查设置中的模型目录"
    if any(s in text for s in ("cuda", "tensorrt", "cudnn")):
        return "显卡推理异常，请查看启动日志或切换模型后端"
    return "人脸识别异常，悬停查看详情"


def retina_outputs(session, image, sync):
    """Keep zero-copy bindings at 640. Let ORT size the other outputs at runtime.

    The supplied det_10g declares 12800 score rows even when a smaller input
    yields 7200, 5408 or 3200. Pre-binding those smaller buffers fails ORT
    validation before inference. DLPack retains the actual result on the GPU.
    """
    import numpy as np
    import torch
    names = ("448", "471", "494", "451", "474", "497", "454", "477", "500")
    h, w = image.shape[-2:]
    shapes = [(2 * (h // stride) * (w // stride), channels)
              for channels in (1, 4, 10) for stride in (8, 16, 32)]
    binding = session.io_binding()
    binding.bind_input("input.1", "cuda", 0, np.float32, tuple(image.shape), image.data_ptr())
    buffers = []
    dynamic = (h, w) != (640, 640)
    for name, shape in zip(names, shapes):
        if dynamic:
            binding.bind_output(name, "cuda", 0)
        else:
            buf = torch.empty(shape, device=image.device, dtype=torch.float32)
            binding.bind_output(name, "cuda", 0, np.float32, shape, buf.data_ptr())
            buffers.append(buf)
    if sync is not None:
        sync.cpu()
    session.run_with_iobinding(binding)
    if dynamic:
        outputs = binding.get_outputs()
        if [tuple(x.shape()) for x in outputs] != shapes:
            raise DetectionSizeError(f"detector output shape incompatible with {w}x{h}")
        if all(hasattr(value, "__dlpack__") for value in outputs):
            buffers = [torch.from_dlpack(value) for value in outputs]
        else:
            # Older ONNX Runtime wheels don't implement DLPack.
            buffers = [torch.from_numpy(a).to(image.device) for a in binding.copy_outputs_to_cpu()]
    return buffers[:3], buffers[3:6], buffers[6:]
