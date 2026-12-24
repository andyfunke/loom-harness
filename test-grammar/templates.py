"""One generic form per break mode (G2.<brk>), instantiated over any observable channel. Blanks: ACCESS = how the test reads the channel
(code lifts it from the port's field names), EXPECT = the stated value or relation (code lifts it from a worked example in the row; otherwise a model fills it)."""
T = {
 "missing":  dict(test="provoke the lawful case; assert the stated thing is present on the channel", blanks=["ACCESS", "EXPECT_PRESENT"], wrong="thing absent", fires="mech-if-example"),
 "extra":    dict(test="provoke a case where the stated thing must not appear; assert it is not present on the channel", blanks=["ACCESS", "FORBIDDEN"], wrong="thing present", fires="mech-if-example"),
 "wrong":    dict(test="provoke the lawful case; assert the channel equals the stated value, type and shape", blanks=["ACCESS", "EXPECT_VALUE"], wrong="other value, type or shape", fires="mech-if-example"),
 "reorder":  dict(test="provoke two or more items; assert the channel lists them in the stated order and tie rule", blanks=["ACCESS", "ORDER_KEY"], wrong="other order", fires="fill"),
 "dup":      dict(test="provoke one logical item twice; assert the channel holds or counts it once", blanks=["ACCESS", "IDENTITY_KEY"], wrong="counted twice", fires="mech-if-example"),
 "stale":    dict(test="make an older then a newer value; assert the channel shows the newer after the change", blanks=["ACCESS", "CHANGE_OP"], wrong="old value survives", fires="fill"),
 "partial":  dict(test="provoke a multi-part case (many parts, or interruption); assert all parts or none are on the channel", blanks=["ACCESS", "PARTS"], wrong="some parts dropped", fires="fill"),
 "leak":     dict(test="act as principal or context A; assert B's data or the forbidden context is not reachable on the channel", blanks=["ACCESS", "BOUNDARY"], wrong="crosses boundary", fires="fill"),
 "race":     dict(test="deliver the same inputs in two or more orders or concurrently; assert equal channel results", blanks=["ACCESS", "INPUTS"], wrong="depends on arrival order", fires="mech-if-example"),
 "silent":   dict(test="cause a fault on purpose; assert the channel reports it and does not claim success", blanks=["ACCESS", "FAULT", "REPORT_FORM"], wrong="fault swallowed", fires="fill"),
 "nondet":   dict(test="run the same input twice (or N times); assert equal channel results", blanks=["ACCESS", "INPUT"], wrong="differs between runs", fires="mech"),
 "unbound":  dict(test="provoke an input far past the stated bound; assert the channel stays within the bound", blanks=["ACCESS", "BOUND", "SCALE"], wrong="grows without bound", fires="mech-if-example"),
 "identity": dict(test="provoke two things that look alike (merge test) and one thing in two spellings (split test); assert as stated", blanks=["ACCESS", "SAME_PAIRS", "DIFF_PAIRS"], wrong="merged or split", fires="fill"),
 "lossy":    dict(test="push a value through the conversion; assert the channel returns it equal after the stated inverse", blanks=["ACCESS", "CONVERSION", "INVERSE"], wrong="information lost", fires="fill"),
 "nonidem":  dict(test="apply the operation twice; assert the channel equals the result after one application", blanks=["ACCESS", "OPERATION"], wrong="second pass differs", fires="mech"),
 "boundary": dict(test="provoke the values just below, at and just above each stated edge; assert the stated behaviour at each", blanks=["ACCESS", "EDGES", "RULE_AT_EDGE"], wrong="wrong exactly at the edge", fires="fill"),
 "orphan":   dict(test="start then end the owner (quit, dispose, close); assert nothing the operation started or took remains (processes, files, listeners, handles)", blanks=["ACCESS", "OWNER_END", "RESIDUE_PROBE"], wrong="residue left", fires="mech-if-example"),
 "overreach":dict(test="act as a principal holding exactly the stated rights; attempt each unstated action; assert each is refused or not performed", blanks=["ACCESS", "RIGHTS", "UNSTATED_ACTIONS"], wrong="acts beyond rights", fires="fill"),
}
