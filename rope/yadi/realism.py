"""Tone and texture matching on aligned RGB crops (CHW, 0..255).
No model files, CPU readbacks or random frame noise. The caller applies alpha once.
"""
import time
import torch
import torch.nn.functional as F

def _luma(rgb):
    return .24*rgb[:1] + .67*rgb[1:2] + .09*rgb[2:3]

def _blur(x, n=3):
    return F.avg_pool2d(x, n, stride=1, padding=n//2, count_include_pad=False)

def _gain(params, name):
    return min(1., max(0., float(params.get('Yadi'+name+'Slider', 0))/100.))

def _directional(y, target):
    # Soften along the direction in which the target has less detail.
    horizontal = F.avg_pool2d(y, (1,5), 1, (0,2), count_include_pad=False)
    vertical = F.avg_pool2d(y, (5,1), 1, (2,0), count_include_pad=False)
    gx = (target[:,:,1:] - target[:,:,:-1]).abs().mean()
    gy = (target[:,1:,:] - target[:,:-1,:]).abs().mean()
    aniso = ((gx-gy)/(gx+gy+1.) * 2).clamp(-1,1)
    return (horizontal-y)*(-aniso).relu() + (vertical-y)*aniso.relu()

def _smooth(offset, mean, state, amount, epoch, center):
    # Only live capture has an ordered stream. Store six scalars per target.
    now=time.monotonic()
    last = state.get("_yadi_light")
    if last is not None:
        seen, old_epoch, position, old_mean, old_offset = last
        if (epoch == old_epoch and 0 <= now-seen < .45 and
                abs(position[0]-center[0])+abs(position[1]-center[1]) < .24 and
                old_mean.device == mean.device):
            keep = (1. - (mean-old_mean).abs().mean()/24.).clamp(0,1)
            offset = torch.lerp(offset, old_offset, keep * amount * .88)
    state["_yadi_light"] = (now, epoch, center, mean.detach(), offset.detach())
    return offset

@torch.no_grad()
def match(swap, original, alpha, params, *, state=None, epoch=0, center=(0.,0.)):
    if not params.get("YadiEnabledSwitch",False):
        return swap
    x=swap.float()
    ref=original.float()
    tone, light, detail, motion, grain, smoothing = (
        _gain(params,k) for k in ("Tone","Light","Detail","Motion","Grain","Smooth"))
    if not (tone or light or detail or motion or grain):
        return swap
    mask=alpha.float().clamp(0,1)
    ry=_luma(ref)
    weight=mask * (.15 + .85*torch.minimum(ry/32., (255.-ry)/30.).clamp(0,1))
    weight=weight / weight.sum().clamp_min(1.)
    def mean(t):
        return (t*weight).sum((1,2),keepdim=True)
    # Local light comes from a small blurred luminance field, never face edges.
    if tone or light:
        ref_mean, cur_mean=mean(ref),mean(x)
        change=(ref_mean-cur_mean).clamp(-45,45)
        if state is not None and smoothing:
            change=_smooth(change, ref_mean, state, smoothing, epoch, center)
        if light:
            delta=ry-_luma(x)
            low=F.adaptive_avg_pool2d(torch.cat(((delta-mean(delta))*mask,mask)),(8,8))
            low=_blur(low,3)
            field=low[:1]/low[1:].clamp_min(.2)
            field=F.interpolate(field.unsqueeze(0),size=x.shape[-2:],mode='bilinear',
                                align_corners=False)[0]
            x=x+light * field.clamp(-22,22)
        if tone:
            x=x+change*tone
    if detail or grain or motion:
        y=_luma(x)
        residual=torch.cat([y,ry])
        fine, real=(residual-_blur(residual)).split(1)
        if detail or motion:
            v,u=mean(fine.abs()),mean(real.abs())
            excess=((v-u)/(v+u+.6)).clamp(-.55,.9)
            if detail:
                # Prefer softness to artificial over-sharpening.
                amount=torch.where(excess>0,excess*1.5,excess*.46).clamp(-.22,.92)
                x=x - fine * (amount*detail)
            if motion:
                x=x + _directional(y,ry)*motion*(.3+excess.relu()*.7)
        if grain:
            # Avoid copying contours, lashes, text and harsh blocking. The original
            # frame supplies the noise pattern and amplitude, including zero noise.
            flat=(1.-_blur(real.abs(),5)/6.).clamp(0,1).square()
            noise=real.clamp(-5.,5.)*flat
            existing=(mean(fine.abs()*flat)/(mean(noise.abs())+.08)).clamp(0,1)
            x=x+grain*(1.-existing)*noise
    return x.clamp(0.,255.)
