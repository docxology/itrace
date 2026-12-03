# Methods: gaze geometry {#sec:geometry}

The geometry layer converts screen offsets to degrees of visual angle (dva) and
maps image landmarks to estimated gaze angles. Pixel offsets from screen centre
are converted by the exact relation

$$ \theta = \arctan(s_\text{cm} / d_\text{cm}) $$ {#eq:pix2deg}

where $s_{\mathrm{cm}}$ is the offset in centimetres (pixels times the screen's
cm-per-pixel) and $d_{\mathrm{cm}}$ the viewing distance. The inverse of
[@eq:pix2deg], `deg2pix`, round-trips to floating-point tolerance for angles
between $-90^\circ$ and $90^\circ$, excluding the endpoints.

For appearance-based capture, normalised iris displacement within the eye
aperture is mapped to eyeball rotation through a sphere model,

$$ \theta_{\mathrm{gaze}} = \arcsin\!\big(o \cdot \sin\theta_{\max}\big) $$ {#eq:iris}

with $o \in [-1, 1]$ the normalised iris offset and $\theta_{\max}$ the angle at
full deflection. The map ([@eq:iris]) is monotone and odd for the configured acute
angle. The landmark adapter divides the offset by half the span between the eye
corners. A separate geometry helper rescales pixel offsets using the ratio of
reference to measured interocular distance. Both ratios are invariant when the
measured numerator and denominator scale together. Perspective can change the
projected iris offset and corner span by different amounts.

For screen-coordinate streams, the detector negates the downward-positive
vertical displacement to report $0^\circ$ right and $+90^\circ$ up. The landmark
adapter returns upward-positive pitch. Feeding that pitch directly into the
same detector mirrors vertical directions, including in the 3-D scene's event
report. The iris map rejects nonfinite offsets. Gaze streams can retain missing
samples for quality diagnostics.
