#!/usr/bin/env python3
"""M858 (analyses/M858_spec.md Rev 3, ruling D2): the faithfulness anchor of the histogram-reading blocks (engineOnRule, rpmOptBand, rpmModeCentres). The sidecars of those blocks count seconds on the FORMER histogram edges
(bin 0 below the 300 rpm edge), so their gates compare against the labelled sensitivity block rpmDistributionSensitivity300 (the former basis, byte-identical to the pre-M858 rpmDistribution) and additionally assert that bins 2 to 12 of the
displayed primary rpmDistribution equal the sensitivity (they are unchanged by construction). A payload without the sensitivity key (pre-M858) anchors on rpmDistribution itself."""


def anchor_block(A):
    """returns (block the sidecar histogram is compared against, bins2to12Equal)"""
    prim = A["rpmDistribution"]
    sens = A.get("rpmDistributionSensitivity300")
    if sens is None:
        return prim, True
    eq = bool(prim["bins"][2:] == sens["bins"][2:] and prim["pooledHours"][2:] == sens["pooledHours"][2:] and prim["pooledPct"][2:] == sens["pooledPct"][2:]
              and set(prim["byClass"]) == set(sens["byClass"]) and all(prim["byClass"][k]["hours"][2:] == sens["byClass"][k]["hours"][2:] and prim["byClass"][k]["pct"][2:] == sens["byClass"][k]["pct"][2:] for k in sens["byClass"])
              and prim["coverage"]["nDrives"] == sens["coverage"]["nDrives"])
    return sens, eq
