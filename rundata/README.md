# Run evidence

Run 140301 pairs the recorded controller export (cycles.csv) with final_placements.json and run_summary.json. Their part IDs refer to simulated CAD objects. The restored run has its own IDs.

The placement verifier checks the recorded CAD origins and orientations against the box interior and the six assigned poses in the runtime package's `actor_config.json`. The station policy permits 1 mm of position error and 2° of rotation error from the assigned pose. The upright packing pose rotates the elbow's CAD frame by 70° about Y.

events.csv retains the 24 verification records in source order from the actor JSONL identified by evidence_sha256.source_actor_jsonl in run_summary.json. The projection preserves detail.id without braces, virtualTimeMs and detail.slot for box releases. C1 and C2 are detail.contact on actual_contact_and_attachment_verified. Fixture and box rows come from release_fixture_geometry_verified and release_box_geometry_verified respectively. The first timestamp in each plotted sequence comes from vision_virtual_ms in cycles.csv. The RAPID clock covers the complete motion sequence, so its value is shown separately from the capture-to-release intervals.

baseline.csv and optimized.csv are the unmodified controller exports from batches 10003 and 10004. Their paired cases share XY offsets and box indices. The comparison uses unrounded means (82.6294 and 78.71635 s). [batch_optimization.json](batch_optimization.json) records whole-batch virtual times of 1654.388 and 1576.056 s for the same two runs. Throughput compares 20 divided by each batch time. The raw project journal and actor stream contain machine-specific details and stay outside this extract.
