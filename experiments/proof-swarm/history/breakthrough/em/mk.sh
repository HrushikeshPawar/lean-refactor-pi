#!/bin/bash
# usage: mk.sh proofbody-file(starting at 'lemma ...') out.lean
D=$(dirname $0)
{ cat <<'H'
import Physlib.Electromagnetism.Dynamics.IsExtrema
namespace Electromagnetism
open Module realLorentzTensor
open TensorSpecies
open Tensor ContDiff
namespace ElectromagneticPotential
open TensorSpecies
open Tensor
open SpaceTime
open TensorProduct
open minkowskiMatrix
open InnerProductSpace
open Lorentz.Vector
open Time Space
attribute [-simp] Fintype.sum_sum_type
attribute [-simp] Nat.succ_eq_add_one
variable {d : ℕ}
set_option Elab.async false in
#count_heartbeats in
H
sed 's/lemma time_deriv_time_deriv_electricField_of_isExtrema/lemma tt_test/' $1
} > $2
