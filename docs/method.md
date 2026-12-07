# Statistics

## Non-detects

A non-detect is a result reported as below the limit of detection (LOD). Three values are substituted in turn:

    lower bound (LB)    0
    middle bound (MB)   LOD / 2
    upper bound (UB)    LOD

and the mean is computed with each. This is the substitution approach described by the European Food Safety Authority in *Management of left-censored data in dietary exposure assessment of chemical substances* (EFSA Journal 2010; 8(3):1557). The median and the 90th percentile are computed from the middle-bound values.

## Percentiles

Linear interpolation between order statistics. For n sorted values x_0 … x_(n−1) and percentile q:

    position = (n − 1) · q / 100
    value    = x_floor + (x_ceil − x_floor) · (position − floor(position))

## Share above an action level

A sample counts as above the level when it is detected and its result is greater than the level. With k such samples among n:

    share = k / n

and the 95% confidence interval is the Wilson score interval

    centre = (p + z²/2n) / (1 + z²/n)
    half   = z · √( p(1 − p)/n + z²/4n² ) / (1 + z²/n)        z = 1.96,  p = k/n

Non-detects whose LOD is above the level are counted separately, because they cannot show that the sample is below the level.
