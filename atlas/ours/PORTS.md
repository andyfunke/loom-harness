# Every port

Status: filled, partial, declared_never_filled, unknown. Full records and examples are in overlay.json.

## S01 chiron.install (chiron-constellation, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S01.I01 | in | package | UniversePackage | 0 | context | filled |  | host side: Chiron dispatch.py verify(package) before Horus starts; not a frame field |
| S01.O01 | out | universe | UniverseBinding | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S02 horus.admit (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S02.I01 | in | universe | UniverseBinding | 1 | context | filled | inputs | the whole step result is carried; the port is not named or separated |
| S02.I02 | in | user.go | CommissionInstruction | 0 | context | declared_never_filled |  | no frame field or reply carries the go instruction; the manifest file stands in for it |
| S02.I03 | in | uberspec | SourceBytes | 0 | context | partial | slice | only when the host passes --slices; a worker gets its own pieces, never the whole file |
| S02.O01 | out | commission | Commission | 3 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S02.O02 | out | authority | AuthorityRevision | 3 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S02.O03 | out | root | RootObligation | 3 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S03 horus.epochs (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S03.I01 | in | commission | Commission | 1 | context | unknown |  | not located |
| S03.I02 | in | authority | AuthorityRevision | 1 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S03.I03 | in | root | RootObligation | 1 | context | partial | entry | manifest cards and crossings by reference; no root object |
| S03.I04 | in | expected_ports | ExpectedPortGraph | 1 | context | filled | inputs | the whole step result is carried; the port is not named or separated |
| S03.O01 | out | epoch | EpochFrame | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S04 hecate.enumerate (triple-hecate, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S04.I01 | in | epoch | EpochFrame | 1 | context | filled | scope | job + scope + entry stand for the epoch |
| S04.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S04.O01 | out | case_list | CaseTree | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S04.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |

## S05 megistus.testgen (trismegistus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S05.I01 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S05.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S05.I03 | in | case_list | CaseTree | 1 | required | filled | inputs | the whole step result is carried; the port is not named or separated |
| S05.O01 | out | test_candidate | TestCandidate | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S05.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S05.O03 | out | convergence_frame | ConvergenceFrame | 3 | required | declared_never_filled |  | nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision |

## S06 megistus.test_gate (trismegistus, judged_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S06.I01 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S06.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S06.I03 | in | test_candidate | TestCandidate | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S06.O01 | out | frozen_tests | QualifiedTests | 6 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S06.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S06.O03 | out | convergence_frame | ConvergenceFrame | 3 | required | declared_never_filled |  | nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision |

## S07 megistus.plan (trismegistus, judged_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S07.I01 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S07.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S07.I03 | in | frozen_tests | QualifiedTests | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S07.O01 | out | qualified_plan | QualifiedPlan | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S07.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S07.O03 | out | convergence_frame | ConvergenceFrame | 3 | required | declared_never_filled |  | nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision |

## S08 megistus.code (trismegistus, judged_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S08.I01 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S08.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S08.I03 | in | frozen_tests | QualifiedTests | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S08.I04 | in | qualified_plan | QualifiedPlan | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S08.O01 | out | candidate_code | ImplementationCandidate | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S08.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S08.O03 | out | convergence_frame | ConvergenceFrame | 3 | required | declared_never_filled |  | nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision |

## S09 horus.epoch_join (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S09.I01 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S09.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S09.I03 | in | frozen_tests | QualifiedTests | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S09.I04 | in | candidate_code | ImplementationCandidate | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S09.I05 | in | child_qualified_if_applicable | QualifiedEpoch | 1 | context | unknown |  | not located |
| S09.O01 | out | epoch_candidate | EpochArtifact | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S09.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S09.O03 | out | rivals | RivalSet | 1 | required | declared_never_filled |  | never produced as a value; Janus is reached only by a Lovelace review decision |

## S10 horus.epoch_qualify (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S10.I01 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S10.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S10.I03 | in | frozen_tests | QualifiedTests | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S10.I04 | in | epoch_candidate | EpochArtifact | 1 | required | filled | inputs | the whole step result is carried; the port is not named or separated |
| S10.O01 | out | epoch_qualified | QualifiedEpoch | 4 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S10.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S10.O03 | out | epoch_delivery | EpochDelivery | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S11 canary.expected (canary, healing_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S11.I01 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S11.I02 | in | frame | ExecutionFrame | 0 | context | filled | address | the frame itself |
| S11.O01 | out | placement_roster | ExpectedObservationRoster | 2 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S12 canary.actual (canary, healing_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S12.I01 | in | placement_roster | ExpectedObservationRoster | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S12.I02 | in | actual_read | ActualConsumption | 0 | context | partial | fault | healing frames carry fault and caller; no read-receipt value is passed in |
| S12.O01 | out | read_receipt | CanaryReceipt | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S13 canary.settle (canary, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S13.I01 | in | placement_roster | ExpectedObservationRoster | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S13.I02 | in | settled_cut | SettledPopulation | 1 | context | filled | inputs | the whole step result is carried; the port is not named or separated |
| S13.I03 | in | read_receipts | CanaryReceipt | 1 | context | unknown |  | not located |
| S13.O01 | out | matrix | CanaryMatrix | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S14 ada.checkpoint (lovelace, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S14.I01 | in | frame | ExecutionFrame | 6 | context | filled | address | the frame itself |
| S14.I02 | in | current_observations | Evidence | 7 | required | unknown |  | producers never ran in any capture |
| S14.O01 | out | continuation_decision | ContinuationDecision | 1 | required | filled | reply.decision | one reply value per step; named outputs of a station are not separated |

## S15 janus.compare (janus, ada_branch_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S15.I01 | in | authority | AuthorityRevision | 0 | context | unknown |  | station runs only if Lovelace returns "material_rivals"; not exercised |
| S15.I02 | in | rivals | RivalSet | 5 | context | unknown |  | station runs only if Lovelace returns "material_rivals"; not exercised |
| S15.I03 | in | current_evidence | Evidence | 0 | context | unknown |  | station runs only if Lovelace returns "material_rivals"; not exercised |
| S15.O01 | out | rival_ruling | JanusRuling | 3 | required | unknown |  | station runs only if Lovelace returns "material_rivals"; not exercised |
| S15.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |

## S16 reaper.inquire (reaper, judged_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S16.I01 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S16.I02 | in | matrix | CanaryMatrix | 1 | required | filled | inputs | the whole step result is carried; the port is not named or separated |
| S16.I03 | in | settled_cut | SettledPopulation | 1 | context | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S16.I04 | in | current_evidence | Evidence | 2 | context | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S16.O01 | out | finding | CausalFinding | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S16.O02 | out | unresolved | OpenResidual | 0 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S16.O03 | out | rivals | RivalSet | 1 | required | declared_never_filled |  | never produced as a value; Janus is reached only by a Lovelace review decision |

## S17 horus.flash (horus, healing_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S17.I01 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S17.I02 | in | finding | CausalFinding | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S17.I03 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S17.I04 | in | repair_grant | RepairAuthorization | 0 | context | filled | finding | the Reaper reply fields finding + grant, in context "finding" |
| S17.O01 | out | changed_premise | QualifiedCorrection | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S17.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |

## S18 horus.reopen (horus, healing_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S18.I01 | in | changed_premise | QualifiedCorrection | 2 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S18.I02 | in | epoch | EpochFrame | 0 | context | filled | scope | job + scope + entry stand for the epoch |
| S18.I03 | in | current_evidence | Evidence | 0 | context | partial | admitted_inputs | no single current-evidence value; suites, gate_failures and prior results are passed instead |
| S18.O01 | out | resume_frame | ContinuationFrame | 0 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S19 horus.defer (horus, ada_branch_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S19.I01 | in | frame | ExecutionFrame | 0 | context | unknown |  | station runs only if Lovelace returns "blocked"; not exercised |
| S19.I02 | in | blocker | BlockedObligation | 1 | context | unknown |  | station runs only if Lovelace returns "blocked"; not exercised |
| S19.I03 | in | current_evidence | Evidence | 0 | context | unknown |  | station runs only if Lovelace returns "blocked"; not exercised |
| S19.O01 | out | saved_continuation | SavedContinuation | 2 | required | unknown |  | station runs only if Lovelace returns "blocked"; not exercised |

## S20 horus.resume (horus, ada_branch_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S20.I01 | in | saved_continuation | SavedContinuation | 1 | required | unknown |  | station runs only if Lovelace returns "released"; not exercised |
| S20.I02 | in | changed_prerequisite_or_reconciled_effect | ReopeningEvidence | 0 | context | unknown |  | station runs only if Lovelace returns "released"; not exercised |
| S20.O01 | out | resume_frame | ContinuationFrame | 0 | required | unknown |  | station runs only if Lovelace returns "released"; not exercised |

## S21 horus.root_join (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S21.I01 | in | root | RootObligation | 0 | context | partial | entry | manifest cards and crossings by reference; no root object |
| S21.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S21.I03 | in | root_frozen_tests | QualifiedTests | 1 | required | declared_never_filled |  | no captured frame references the producer |
| S21.I04 | in | all_required_epoch_qualified | QualifiedEpoch | 1 | context | unknown |  | not located |
| S21.I05 | in | root_integration_if_applicable | QualifiedEpoch | 1 | context | partial | admitted_inputs | inside the prior-job bundle |
| S21.I06 | in | qualified_wiring | QualifiedWiring | 1 | required | declared_never_filled |  | no captured frame references the producer |
| S21.I07 | in | qualified_wire_matrix | QualifiedWireMatrix | 1 | required | declared_never_filled |  | no captured frame references the producer |
| S21.O01 | out | root_qualified | QualifiedRoot | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S21.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |

## S22 horus.reduce (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S22.I01 | in | root_qualified | QualifiedRoot | 1 | required | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S22.I02 | in | rival_rulings_if_applicable | JanusRuling | 1 | context | unknown |  | not located |
| S22.O01 | out | release_snapshot | ReleasedSnapshot | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S23 horus.deliver (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S23.I01 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S23.I02 | in | release_snapshot | ReleasedSnapshot | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S23.I03 | in | current_evidence | Evidence | 0 | context | partial | admitted_inputs | no single current-evidence value; suites, gate_failures and prior results are passed instead |
| S23.I04 | in | qualified_wire_matrix | QualifiedWireMatrix | 1 | required | declared_never_filled |  | no captured frame references the producer |
| S23.O01 | out | artifact | ArtifactDelivery | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S23.O02 | out | report | RunReport | 0 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S23.O03 | out | continuation | ReturnAddress | 0 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S24 horus.reproduce (horus, ada_branch_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S24.I01 | in | artifact | ArtifactDelivery | 1 | required | unknown |  | station runs only if Lovelace returns "descendants_required"; not exercised |
| S24.I02 | in | authority | AuthorityRevision | 0 | context | unknown |  | station runs only if Lovelace returns "descendants_required"; not exercised |
| S24.I03 | in | reproduction_commission | NativeReproductionMandate | 0 | context | unknown |  | station runs only if Lovelace returns "descendants_required"; not exercised |
| S24.O01 | out | descendant_artifact | ArtifactDelivery | 0 | required | unknown |  | station runs only if Lovelace returns "descendants_required"; not exercised |
| S24.O02 | out | lineage_report | NativeLineageReport | 0 | required | unknown |  | station runs only if Lovelace returns "descendants_required"; not exercised |

## S25 horus.settle (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S25.I01 | in | terminal_node_receipts | TerminalReceipt | 0 | context | filled | cut | cut bundle of accepted results plus residuals |
| S25.I02 | in | defects | DefectReceipt | 16 | required | unknown |  | producers never ran in any capture |
| S25.I03 | in | current_evidence | Evidence | 0 | context | partial | suites | no single current-evidence value; suites, gate_failures and prior results are passed instead |
| S25.O01 | out | settled_cut | SettledPopulation | 3 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S25.O02 | out | current_evidence | Evidence | 2 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |

## S26 horus.partial (horus, never_seen)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S26.I01 | in | settled_cut | SettledPopulation | 1 | context | unknown |  | station runs only if Lovelace returns "None"; not exercised |
| S26.I02 | in | current_evidence | Evidence | 1 | context | unknown |  | station runs only if Lovelace returns "None"; not exercised |
| S26.I03 | in | saved_continuations_if_applicable | SavedContinuation | 1 | context | unknown |  | station runs only if Lovelace returns "None"; not exercised |
| S26.O01 | out | artifact | ArtifactDelivery | 0 | required | unknown |  | station runs only if Lovelace returns "None"; not exercised |
| S26.O02 | out | report | RunReport | 0 | required | unknown |  | station runs only if Lovelace returns "None"; not exercised |
| S26.O03 | out | continuation | ReturnAddress | 0 | required | unknown |  | station runs only if Lovelace returns "None"; not exercised |

## S27 horus.port_contract (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S27.I01 | in | commission | Commission | 1 | context | filled | inputs | the whole step result is carried; the port is not named or separated |
| S27.I02 | in | authority | AuthorityRevision | 1 | context | filled | inputs | the whole step result is carried; the port is not named or separated |
| S27.I03 | in | root | RootObligation | 1 | context | filled | inputs | the whole step result is carried; the port is not named or separated |
| S27.O01 | out | expected_ports | ExpectedPortGraph | 6 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S27.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S27.O03 | out | rivals | RivalSet | 1 | required | declared_never_filled |  | never produced as a value; Janus is reached only by a Lovelace review decision |

## S28 megistus.root_integration_testgen (trismegistus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S28.I01 | in | authority | AuthorityRevision | 1 | context | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S28.I02 | in | root | RootObligation | 1 | context | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S28.I03 | in | expected_ports | ExpectedPortGraph | 1 | context | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S28.O01 | out | integration_tests | QualifiedIntegrationTests | 2 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S28.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S28.O03 | out | convergence_frame | ConvergenceFrame | 3 | required | declared_never_filled |  | nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision |

## S29 horus.swarm_dispatch (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S29.I01 | in | epoch | EpochFrame | 1 | context | filled | scope | job + scope + entry stand for the epoch |
| S29.I02 | in | expected_ports | ExpectedPortGraph | 1 | context | filled | admitted_inputs | port_contract result |
| S29.I03 | in | commission | Commission | 1 | context | unknown |  | not located |
| S29.O01 | out | epoch_dispatch | EpochFrame | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S29.O02 | out | swarm_roster | SwarmRoster | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S29.O03 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |

## S30 horus.swarm_collect (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S30.I01 | in | epoch_deliveries | EpochDelivery | 1 | context | unknown |  | not located |
| S30.I02 | in | swarm_rosters | SwarmRoster | 1 | context | unknown |  | not located |
| S30.I03 | in | expected_ports | ExpectedPortGraph | 1 | context | filled | admitted_inputs | port_contract result |
| S30.I04 | in | current_evidence | Evidence | 0 | context | partial | admitted_inputs | no single current-evidence value; suites, gate_failures and prior results are passed instead |
| S30.O01 | out | swarm_deliveries | QualifiedSwarmDeliverySet | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S30.O02 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S30.O03 | out | rivals | RivalSet | 1 | required | declared_never_filled |  | never produced as a value; Janus is reached only by a Lovelace review decision |

## S31 horus.wire (horus, standard)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S31.I01 | in | root | RootObligation | 0 | context | partial | entry | manifest cards and crossings by reference; no root object |
| S31.I02 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S31.I03 | in | expected_ports | ExpectedPortGraph | 1 | context | filled | admitted_inputs | port_contract result |
| S31.I04 | in | integration_tests | QualifiedIntegrationTests | 1 | required | declared_never_filled |  | no captured frame references the producer |
| S31.I05 | in | swarm_deliveries | QualifiedSwarmDeliverySet | 1 | required | filled | inputs | the whole step result is carried; the port is not named or separated |
| S31.I06 | in | root_frozen_tests | QualifiedTests | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S31.I07 | in | root_integration_if_applicable | QualifiedEpoch | 1 | context | filled | admitted_inputs | the whole step result is carried; the port is not named or separated |
| S31.O01 | out | wired_candidate | WiredRootCandidate | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S31.O02 | out | wire_matrix | WireMatrix | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S31.O03 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S31.O04 | out | rivals | RivalSet | 1 | required | declared_never_filled |  | never produced as a value; Janus is reached only by a Lovelace review decision |

## S32 megistus.wire_gate (trismegistus, judged_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S32.I01 | in | authority | AuthorityRevision | 0 | context | filled | revision | authority revision string (identity.authority / revision); no grant object is passed |
| S32.I02 | in | expected_ports | ExpectedPortGraph | 1 | context | filled | admitted_inputs | port_contract result |
| S32.I03 | in | integration_tests | QualifiedIntegrationTests | 1 | required | declared_never_filled |  | no captured frame references the producer |
| S32.I04 | in | wired_candidate | WiredRootCandidate | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S32.I05 | in | wire_matrix | WireMatrix | 1 | required | partial |  | the producer ran earlier in the chain, but its result is not handed to this worker |
| S32.I06 | in | current_evidence | Evidence | 0 | context | partial | admitted_inputs | no single current-evidence value; suites, gate_failures and prior results are passed instead |
| S32.O01 | out | qualified_wiring | QualifiedWiring | 1 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S32.O02 | out | qualified_wire_matrix | QualifiedWireMatrix | 2 | required | filled | reply.value | one reply value per step; named outputs of a station are not separated |
| S32.O03 | out | defect | DefectReceipt | 1 | required | declared_never_filled |  | no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals |
| S32.O04 | out | convergence_frame | ConvergenceFrame | 3 | required | declared_never_filled |  | nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision |

## S33 horus.intervene (horus, ada_branch_only)

| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |
|---|---|---|---|---|---|---|---|---|
| S33.I01 | in | convergence_frame | ConvergenceFrame | 6 | required | unknown |  | station runs only if Lovelace returns "stall"; not exercised |
| S33.I02 | in | continuation_decision | ContinuationDecision | 1 | required | unknown |  | station runs only if Lovelace returns "stall"; not exercised |
| S33.O01 | out | recovery_effect | RecoveryEffect | 0 | required | unknown |  | station runs only if Lovelace returns "stall"; not exercised |
| S33.O02 | out | blocker | BlockedObligation | 1 | required | unknown |  | station runs only if Lovelace returns "stall"; not exercised |
| S33.O03 | out | changed_premise | QualifiedCorrection | 1 | required | unknown |  | station runs only if Lovelace returns "stall"; not exercised |

