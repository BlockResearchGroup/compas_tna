# Envelopes

Analytical evaluations take matching one-dimensional X and Y samples.
Each elevation array has shape `(n, 1)` and follows the sample order.
Upper bounds are returned before lower bounds. Mesh envelopes instead
project the supplied form diagram onto geometric surfaces.

Reaction-bound support depends on the concrete envelope. The dome
implementation takes support indices and returns an `(s, 2)` array.

::: compas_tna.envelope.Envelope

::: compas_tna.envelope.BrepEnvelope

::: compas_tna.envelope.MeshEnvelope

::: compas_tna.envelope.sanitize_envelope_mesh

::: compas_tna.envelope.ParametricEnvelope

::: compas_tna.envelope.PavillionVaultEnvelope

::: compas_tna.envelope.PointedVaultEnvelope

::: compas_tna.envelope.DomeEnvelope

::: compas_tna.envelope.CrossVaultEnvelope

::: compas_tna.envelope.BarrelVaultEnvelope
