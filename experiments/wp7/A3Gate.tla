----------------------------- MODULE A3Gate -----------------------------
EXTENDS Naturals
CONSTANT Variant

\* Two signed grants issued at tick zero for one cell, both versions zero.
\* Run r owns nonce r. Static inputs are abstract, not cryptographic checks.
Runs == {1, 2}
End(r) == IF r = 1 THEN 2 ELSE 3
FreshUntil(r) == IF r = 1 THEN 3 ELSE 2
Quota(r) == IF r = 1 THEN 20 ELSE 35
Base(r) == [run |-> r, target |-> 1, quota |-> Quota(r), approver |-> 2, graph |-> TRUE]
Offers(r) == {Base(r), [Base(r) EXCEPT !.quota = Quota(3-r)],
              [Base(r) EXCEPT !.target = 2], [Base(r) EXCEPT !.run = 3-r],
              [Base(r) EXCEPT !.approver = 1], [Base(r) EXCEPT !.graph = FALSE]}

VARIABLES clock, policy, version, view, phase, owner, offer, ledger,
          history, sends, admittedFrom, aligned, faults, gap
vars == <<clock, policy, version, view, phase, owner, offer, ledger,
          history, sends, admittedFrom, aligned, faults, gap>>
stable == <<clock, policy, version>>
proof == <<history, sends, faults, gap>>
waiting == phase \in {"sent", "acked"}
Init ==
  /\ clock = 0 /\ policy = 0 /\ version = 0
  /\ view = "V" /\ phase = "idle" /\ owner = 0
  /\ offer = Base(1) /\ ledger = {} /\ history = {} /\ sends = {}
  /\ admittedFrom = "V" /\ aligned = TRUE /\ faults = {} /\ gap = FALSE

Reserve(r, e) ==
  /\ phase = "idle"
  /\ (view = "V" \/ Variant = "NoView")
  /\ (r \notin ledger \/ Variant = "NoNonce")
  /\ policy = 0 /\ version = 0 /\ clock < End(r) /\ clock < FreshUntil(r)
  /\ (Variant = "NoBinding" \/
       (e.run = r /\ e.target = 1 /\ e.quota = Quota(r)))
  /\ (Variant = "NoSeparation" \/ e.approver # 1)
  /\ (Variant = "NoGraph" \/ e.graph)
  /\ owner' = r /\ offer' = e /\ admittedFrom' = view
  /\ phase' = "held" /\ view' = "P"
  /\ ledger' = ledger \cup {r} /\ history' = history \cup {r}
  /\ faults' = IF r \in history THEN {"P1"} ELSE {}
  /\ UNCHANGED <<stable, sends, aligned, gap>>

\* Audit events against the pre-send snapshot. Ghost fields never enable events.
Flag(ok, label) == IF ok THEN {} ELSE {label}
Dispatch ==
  /\ phase = "held" /\ view = "P" /\ owner \in ledger
  /\ (Variant = "NoPolicyFence" \/ policy = 0)
  /\ (Variant = "NoVersionFence" \/ version = 0)
  /\ (Variant = "NoExpiryFence" \/ clock < End(owner))
  /\ (Variant = "NoAgeFence" \/ clock < FreshUntil(owner))
  /\ faults' = (Flag(<<offer.run, offer.target, offer.quota>> =
                       <<owner, 1, Quota(owner)>> /\ policy = 0 /\ version = 0
                       /\ clock < End(owner) /\ owner \in history, "P1")
                 \cup Flag(offer.approver # 1, "P2")
                 \cup Flag(offer.graph /\ clock < FreshUntil(owner)
                           /\ offer.run = owner /\ offer.target = 1, "P3")
                 \cup Flag(owner \notin sends /\ policy = 0 /\ version = 0
                           /\ clock < End(owner), "P4")
                 \cup Flag(admittedFrom = "V", "P5"))
  /\ gap' = (gap \/ ~aligned)
  /\ sends' = sends \cup {owner} /\ phase' = "sent" /\ aligned' = FALSE
  /\ UNCHANGED <<stable, view, owner, offer, ledger, history, admittedFrom>>

Ack ==
  /\ phase = "sent" /\ phase' = "acked"
  /\ view' = IF Variant = "TrustAck" THEN "V" ELSE view
  /\ UNCHANGED <<stable, owner, offer, ledger, proof, admittedFrom, aligned>>

\* A mismatch can exist before it becomes visible to the monitor.
Drift ==
  /\ aligned /\ aligned' = FALSE
  /\ UNCHANGED <<stable, view, phase, owner, offer, ledger, proof, admittedFrom>>
Apply ==
  /\ waiting /\ ~aligned /\ aligned' = TRUE
  /\ UNCHANGED <<stable, view, phase, owner, offer, ledger, proof, admittedFrom>>

Close(v) ==
  /\ view' = v /\ phase' = "idle" /\ owner' = 0 /\ offer' = Base(1)
  /\ admittedFrom' = "V" /\ UNCHANGED <<stable, proof>>
Observe ==
  /\ (waiting \/ (view \in {"V","P","U"} /\ ~aligned))
  /\ Close(IF aligned THEN "V" ELSE "D")
  /\ UNCHANGED <<aligned, ledger>>
Restart ==
  /\ phase # "idle" /\ Close("U")
  /\ ledger' = IF Variant = "ForgetLedger" THEN {} ELSE ledger
  /\ UNCHANGED aligned
Timeout ==
  /\ phase # "idle" /\ Close("U") /\ UNCHANGED <<aligned, ledger>>
CheckedRecovery ==
  /\ view \in {"U","D"} /\ Close("V")
  /\ aligned' = TRUE /\ UNCHANGED ledger

Tick ==
  /\ clock < 3 /\ clock' = clock + 1
  /\ UNCHANGED <<policy, version, view, phase, owner, offer, ledger,
                 proof, admittedFrom, aligned>>
ChangePolicy ==
  /\ policy = 0 /\ policy' = 1
  /\ UNCHANGED <<clock, version, view, phase, owner, offer, ledger,
                 proof, admittedFrom, aligned>>
ChangeStateVersion ==
  /\ version = 0 /\ version' = 1
  /\ UNCHANGED <<clock, policy, view, phase, owner, offer, ledger,
                 proof, admittedFrom, aligned>>
Next ==
  \/ \E r \in Runs : \E e \in Offers(r) : Reserve(r,e)
  \/ Dispatch \/ Ack \/ Drift \/ Apply \/ Observe \/ Restart \/ Timeout
  \/ CheckedRecovery \/ Tick \/ ChangePolicy \/ ChangeStateVersion

P1 == "P1" \notin faults
P2 == "P2" \notin faults
P3 == "P3" \notin faults
P4 == "P4" \notin faults
P5 == "P5" \notin faults
Durable == ledger = history
Pending == (view = "P") <=> (phase # "idle")
Owned == IF phase = "idle" THEN owner = 0 ELSE owner \in ledger
NoGap == ~gap
BothNotSent == sends # Runs
=============================================================================
