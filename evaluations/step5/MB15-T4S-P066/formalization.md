```lean
open scoped BigOperators
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000

-- A computable prime valuation, used so that the finite certificate is kernel-checkable.
def valFuel (p : ℕ) : ℕ → ℕ → ℕ
  | 0, _ => 0
  | _ + 1, 0 => 0
  | fuel + 1, n + 1 => if (n + 1) % p = 0 then valFuel p fuel ((n + 1) / p) + 1 else 0

def val (p n : ℕ) : ℕ := valFuel p n n

lemma valFuel_eq (p : ℕ) (hp : 2 ≤ p) (hpp : p.Prime) (fuel n : ℕ) (h : n ≤ fuel) :
    valFuel p fuel n = n.factorization p := by
  induction fuel generalizing n with
  | zero =>
    have hn : n = 0 := by omega
    subst n
    simp [valFuel, Nat.factorization]
  | succ fuel ih =>
    cases n with
    | zero => simp [valFuel, Nat.factorization]
    | succ n =>
      by_cases hd : p ∣ n + 1
      · have hpos : 0 < n + 1 := Nat.succ_pos n
        have hlt : (n + 1) / p < n + 1 := Nat.div_lt_self hpos (by omega)
        have hle : (n + 1) / p ≤ fuel := by omega
        rw [valFuel, if_pos (Nat.dvd_iff_mod_eq_zero.mp hd), ih ((n + 1) / p) hle]
        have hdecomp : n + 1 = p * ((n + 1) / p) := (Nat.mul_div_cancel' hd).symm
        conv_rhs => rw [hdecomp]
        have hp0 : p ≠ 0 := by omega
        have hq0 : (n + 1) / p ≠ 0 :=
          (Nat.div_pos (Nat.le_of_dvd hpos hd) (show 0 < p by omega)).ne'
        rw [Nat.factorization_mul hp0 hq0,
          Finsupp.add_apply, Nat.Prime.factorization hpp]
        simp only [Finsupp.single_eq_same]
        omega
      · rw [valFuel, if_neg (by simpa [Nat.dvd_iff_mod_eq_zero] using hd)]
        exact (Nat.factorization_eq_zero_of_not_dvd hd).symm

lemma val_eq_factorization (p n : ℕ) (hp : 2 ≤ p) (hpp : p.Prime) :
    val p n = n.factorization p := valFuel_eq p hp hpp n n le_rfl

def v2 (n : ℕ) : ℕ := val 2 n
def v3 (n : ℕ) : ℕ := val 3 n
def expPair (n : ℕ) : ℕ × ℕ := (v2 n, v3 n)

lemma v2_eq (n : ℕ) : v2 n = n.factorization 2 :=
  val_eq_factorization 2 n (by decide) (by norm_num)
lemma v3_eq (n : ℕ) : v3 n = n.factorization 3 :=
  val_eq_factorization 3 n (by decide) (by norm_num)

def smoothNums : List ℕ :=
  [1,2,4,8,16,32,64,3,6,12,24,48,96,9,18,36,72,27,54,108,81]
def smoothFinset : Finset ℕ := smoothNums.toFinset
def colorNums : Finset ℕ := {23,46,69,92}
def cofNums : Finset ℕ := {1,2,3,4}
def nonSmoothFinset : Finset ℕ :=
  (Finset.Icc 1 114).filter fun x => x ∉ smoothFinset ∧ x ∉ colorNums

def idx (p : ℕ × ℕ) : ℕ := p.1 * 32 + p.2

def reachNums : List ℕ → ℕ
| [] => 1
| n :: ns =>
    let r := reachNums ns
    r ||| (r <<< idx (expPair n))

def RLit : ℕ :=
  8162468629596146310966842465023978095651037482978752154055061416922980521816032363207230262943875840738176012641524227123995879065814331138106818801880944850089184253544780480656365253760232087806696847405875755139544774356307124116381439848650271714099082439191021907535603454432129473803371447392651382848542338387070815339821824787395170183658978943855248990251821509695366903727461394076967509217379509515640672425383300949044558819231743

lemma RLit_eq : RLit = reachNums smoothNums := by rfl

def colorChoices : List (Finset ℕ) :=
  [∅, {1}, {2}, {3}, {4}, {1,2}, {1,3}, {1,4}, {2,3}, {2,4}, {3,4},
   {1,2,3}, {1,2,4}, {1,3,4}, {2,3,4}, {1,2,3,4}]

def cofExp (n : ℕ) : ℕ × ℕ :=
  if n = 1 then (0,0) else if n = 2 then (1,0) else if n = 3 then (0,1) else (2,0)

def qC (C : Finset ℕ) : ℕ × ℕ := ∑ c ∈ C, cofExp c

def maskAt (A B : ℕ) : ℕ :=
  ((colorChoices.map fun C =>
    if (RLit <<< idx (qC C)).testBit (idx (A,B)) then 2 ^ C.card else 0).foldr (· ||| ·) 0)

lemma smooth_card : smoothFinset.card = 21 := by decide
lemma smooth_sum_v2 : (∑ n ∈ smoothFinset, expPair n).1 = 45 := by decide
lemma smooth_sum_v3 : (∑ n ∈ smoothFinset, expPair n).2 = 27 := by decide
lemma cof_sum : qC cofNums = (3,1) := by decide
lemma nonsmooth_sum_v3 : (∑ n ∈ nonSmoothFinset, expPair n).2 = 27 := by decide

lemma colorChoices_toFinset : colorChoices.toFinset = cofNums.powerset := by decide

lemma mem_colorChoices {C : Finset ℕ} (hC : C ⊆ cofNums) : C ∈ colorChoices := by
  apply List.mem_toFinset.mp
  rw [colorChoices_toFinset]
  exact Finset.mem_powerset.mpr hC

lemma cofExp_eq {c : ℕ} (hc : c ∈ cofNums) : cofExp c = expPair c := by
  simp [cofNums] at hc
  rcases hc with rfl | rfl | rfl | rfl <;> decide

lemma qC_eq {C : Finset ℕ} (hC : C ⊆ cofNums) :
    qC C = ∑ c ∈ C, expPair c := by
  unfold qC
  exact Finset.sum_congr rfl fun c hc => cofExp_eq (hC hc)

lemma mask_mem_types : ∀ A : Fin 49, ∀ B : Fin 29,
    maskAt A B ∈ [0,3,7,15,31,6,14,30,12,28,24] := by decide

lemma mask_extreme01 : ∀ A : Fin 49, ∀ B : Fin 29,
    maskAt A B = 3 → A = 0 ∧ B = 0 := by decide

lemma mask_extreme34 : ∀ A : Fin 49, ∀ B : Fin 29,
    maskAt A B = 24 → A = 48 ∧ B = 28 := by decide

lemma idx_add (p q : ℕ × ℕ) : idx (p + q) = idx p + idx q := by
  simp [idx]
  ring

lemma testBit_reachNums (l : List ℕ) (T : Finset ℕ) (hT : T ⊆ l.toFinset) :
    (reachNums l).testBit (idx (∑ n ∈ T, expPair n)) = true := by
  induction l generalizing T with
  | nil =>
    have hTe : T = ∅ := Finset.subset_empty.mp hT
    subst T
    simp [reachNums, idx]
  | cons a l ih =>
    by_cases ha : a ∈ T
    · let U := T.erase a
      have hU : U ⊆ l.toFinset := by
        intro x hx
        have hx' := Finset.mem_erase.mp hx
        have hxl := hT hx'.2
        simpa [List.toFinset_cons, hx'.1] using hxl
      have hsum : (∑ n ∈ T, expPair n) = expPair a + ∑ n ∈ U, expPair n := by
        rw [← Finset.sum_erase_add T expPair ha]
        simp [U, add_comm]
      rw [reachNums]
      rw [hsum, idx_add, Nat.testBit_or, Nat.testBit_shiftLeft]
      have hidx : idx (expPair a) + idx (∑ n ∈ U, expPair n) - idx (expPair a) =
          idx (∑ n ∈ U, expPair n) := by omega
      rw [hidx]
      simp [ih U hU]
    · have hU : T ⊆ l.toFinset := by
        intro x hx
        have hxl := hT hx
        have hxa : x ≠ a := by intro h; subst x; exact ha hx
        simpa [List.toFinset_cons, hxa] using hxl
      rw [reachNums, Nat.testBit_or]
      simp [ih T hU]

lemma testBit_RLit_of_subset {T : Finset ℕ} (hT : T ⊆ smoothFinset) :
    RLit.testBit (idx (∑ n ∈ T, expPair n)) = true := by
  rw [RLit_eq]
  exact testBit_reachNums smoothNums T hT

lemma testBit_foldr_or_of_mem {l : List ℕ} {x k : ℕ} (hx : x ∈ l)
    (hbit : x.testBit k = true) :
    (l.foldr (· ||| ·) 0).testBit k = true := by
  induction l with
  | nil => simp at hx
  | cons y ys ih =>
    rw [List.foldr_cons, Nat.testBit_or]
    rcases List.mem_cons.mp hx with rfl | hx
    · simp [hbit]
    · rw [Bool.or_eq_true]
      exact Or.inr (ih hx)

lemma testBit_maskAt_of_color {A B : ℕ} {C : Finset ℕ}
    (hC : C ∈ colorChoices)
    (hbit : (RLit <<< idx (qC C)).testBit (idx (A,B)) = true) :
    (maskAt A B).testBit C.card = true := by
  apply testBit_foldr_or_of_mem
    (l := colorChoices.map fun D =>
      if (RLit <<< idx (qC D)).testBit (idx (A,B)) then 2 ^ D.card else 0)
    (x := 2 ^ C.card)
  · apply List.mem_map.mpr
    refine ⟨C, hC, ?_⟩
    simp [hbit]
  · simp

lemma maskAt_testBit_of_subset {T C : Finset ℕ}
    (hT : T ⊆ smoothFinset) (hC : C ⊆ cofNums) :
    let p := (∑ n ∈ T, expPair n) + qC C
    (maskAt p.1 p.2).testBit C.card = true := by
  dsimp only
  apply testBit_maskAt_of_color (mem_colorChoices hC)
  rw [idx_add, Nat.testBit_shiftLeft]
  have hidx : idx (∑ n ∈ T, expPair n) + idx (qC C) - idx (qC C) =
      idx (∑ n ∈ T, expPair n) := by omega
  rw [hidx]
  simp [testBit_RLit_of_subset hT]

lemma testBit_foldr_or_iff {l : List ℕ} {k : ℕ} :
    (l.foldr (· ||| ·) 0).testBit k = true ↔ ∃ x ∈ l, x.testBit k = true := by
  induction l with
  | nil => simp
  | cons y ys ih =>
    rw [List.foldr_cons, Nat.testBit_or, Bool.or_eq_true, ih]
    simp [List.mem_cons]

lemma exists_color_of_testBit_maskAt {A B k : ℕ}
    (h : (maskAt A B).testBit k = true) :
    ∃ C : Finset ℕ, C ∈ colorChoices ∧ C.card = k ∧
      (RLit <<< idx (qC C)).testBit (idx (A,B)) = true := by
  change ((colorChoices.map fun C =>
    if (RLit <<< idx (qC C)).testBit (idx (A,B)) then 2 ^ C.card else 0).foldr
      (· ||| ·) 0).testBit k = true at h
  rw [testBit_foldr_or_iff] at h
  rcases h with ⟨x, hx, hxk⟩
  rcases List.mem_map.mp hx with ⟨C, hC, rfl⟩
  by_cases hb : (RLit <<< idx (qC C)).testBit (idx (A,B)) = true
  · refine ⟨C, hC, ?_, hb⟩
    simpa [hb, Nat.testBit_two_pow] using hxk
  · simp [hb] at hxk

lemma smooth_subset_range : smoothFinset ⊆ Finset.Icc 1 114 := by decide
lemma color_subset_range : colorNums ⊆ Finset.Icc 1 114 := by decide
lemma smooth_disjoint_color : Disjoint smoothFinset colorNums := by decide
lemma smoothNums_nodup : smoothNums.Nodup := by decide

lemma smooth_decomp {n : ℕ} (hn : n ∈ smoothFinset) :
    n = 2 ^ (expPair n).1 * 3 ^ (expPair n).2 := by
  have hn' : n ∈ smoothNums := List.mem_toFinset.mp hn
  simp only [smoothNums, List.mem_cons, List.not_mem_nil, or_false] at hn'
  rcases hn' with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl |
    rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> decide

lemma cof_decomp {c : ℕ} (hc : c ∈ cofNums) :
    c = 2 ^ (expPair c).1 * 3 ^ (expPair c).2 := by
  simp [cofNums] at hc
  rcases hc with rfl | rfl | rfl | rfl <;> decide

lemma prod_smooth_eq {T : Finset ℕ} (hT : T ⊆ smoothFinset) :
    (∏ n ∈ T, n) = 2 ^ (∑ n ∈ T, expPair n).1 * 3 ^ (∑ n ∈ T, expPair n).2 := by
  calc
    (∏ n ∈ T, n) = ∏ n ∈ T, (2 ^ (expPair n).1 * 3 ^ (expPair n).2) := by
      apply Finset.prod_congr rfl
      intro n hn
      exact smooth_decomp (hT hn)
    _ = _ := by
      rw [Finset.prod_mul_distrib, Finset.prod_pow_eq_pow_sum, Finset.prod_pow_eq_pow_sum]
      simp only [Prod.fst_sum, Prod.snd_sum]

lemma prod_cof_eq {C : Finset ℕ} (hC : C ⊆ cofNums) :
    (∏ c ∈ C, c) = 2 ^ (qC C).1 * 3 ^ (qC C).2 := by
  calc
    (∏ c ∈ C, c) = ∏ c ∈ C, (2 ^ (cofExp c).1 * 3 ^ (cofExp c).2) := by
      apply Finset.prod_congr rfl
      intro c hc
      rw [cofExp_eq (hC hc)]
      exact cof_decomp (hC hc)
    _ = _ := by
      rw [Finset.prod_mul_distrib, Finset.prod_pow_eq_pow_sum, Finset.prod_pow_eq_pow_sum]
      simp only [qC, Prod.fst_sum, Prod.snd_sum]

lemma coord_bounds {T C : Finset ℕ} (hT : T ⊆ smoothFinset) (hC : C ⊆ cofNums) :
    let p := (∑ n ∈ T, expPair n) + qC C
    p.1 ≤ 48 ∧ p.2 ≤ 28 := by
  have hs2 : (∑ n ∈ T, expPair n).1 ≤ 45 := by
    rw [← smooth_sum_v2]
    simpa only [Prod.fst_sum] using
      (Finset.sum_le_sum_of_subset (f := fun n => (expPair n).1) hT)
  have hs3 : (∑ n ∈ T, expPair n).2 ≤ 27 := by
    rw [← smooth_sum_v3]
    simpa only [Prod.snd_sum] using
      (Finset.sum_le_sum_of_subset (f := fun n => (expPair n).2) hT)
  have hc2 : (qC C).1 ≤ 3 := by
    calc
      (qC C).1 = ∑ c ∈ C, (cofExp c).1 := by simp [qC, Prod.fst_sum]
      _ ≤ ∑ c ∈ cofNums, (cofExp c).1 := Finset.sum_le_sum_of_subset hC
      _ = (qC cofNums).1 := by simp [qC, Prod.fst_sum]
      _ = 3 := by rw [cof_sum]
  have hc3 : (qC C).2 ≤ 1 := by
    calc
      (qC C).2 = ∑ c ∈ C, (cofExp c).2 := by simp [qC, Prod.snd_sum]
      _ ≤ ∑ c ∈ cofNums, (cofExp c).2 := Finset.sum_le_sum_of_subset hC
      _ = (qC cofNums).2 := by simp [qC, Prod.snd_sum]
      _ = 1 := by rw [cof_sum]
  dsimp only
  simp only [Prod.fst_add, Prod.snd_add]
  omega

lemma nonsmooth_bound {Y : Finset ℕ} (hY : Y ⊆ nonSmoothFinset) :
    (∑ y ∈ Y, expPair y).2 ≤ 27 := by
  rw [← nonsmooth_sum_v3]
  simpa only [Prod.snd_sum] using
    (Finset.sum_le_sum_of_subset (f := fun y => (expPair y).2) hY)

lemma factorization_23_mul (c : ℕ) (hc : ¬ 23 ∣ c) :
    (23 * c).factorization 23 = 1 := by
  have hc0 : c ≠ 0 := by intro h; subst c; exact hc (dvd_zero 23)
  rw [Nat.factorization_mul (by norm_num) hc0, Finsupp.add_apply,
    Nat.Prime.factorization (by norm_num : Nat.Prime 23),
    Nat.factorization_eq_zero_of_not_dvd hc]
  simp

lemma factorization_color {x : ℕ} (hx : x ∈ colorNums) :
    x.factorization 23 = 1 := by
  simp only [colorNums, Finset.mem_insert, Finset.mem_singleton] at hx
  rcases hx with rfl | rfl | rfl | rfl
  · exact factorization_23_mul 1 (by decide)
  · exact factorization_23_mul 2 (by decide)
  · exact factorization_23_mul 3 (by decide)
  · exact factorization_23_mul 4 (by decide)

lemma mem_color_of_dvd {x : ℕ} (hx : x ∈ Finset.Icc 1 114) (hd : 23 ∣ x) :
    x ∈ colorNums := by
  rcases hd with ⟨k, rfl⟩
  have hk : 1 ≤ k ∧ k ≤ 4 := by
    have h1 := (Finset.mem_Icc.mp hx).1
    have h2 := (Finset.mem_Icc.mp hx).2
    omega
  have hk4 : k ≤ 4 := hk.2
  interval_cases k <;> simp_all [colorNums]

lemma factorization_not_color {x : ℕ} (hx : x ∈ Finset.Icc 1 114)
    (hc : x ∉ colorNums) : x.factorization 23 = 0 := by
  apply Nat.factorization_eq_zero_of_not_dvd
  intro hd
  exact hc (mem_color_of_dvd hx hd)

lemma div23_mem_cof {x : ℕ} (hx : x ∈ colorNums) : x / 23 ∈ cofNums := by
  simp only [colorNums, Finset.mem_insert, Finset.mem_singleton] at hx
  rcases hx with rfl | rfl | rfl | rfl <;> decide

lemma color_div {x : ℕ} (hx : x ∈ colorNums) : x = 23 * (x / 23) := by
  simp only [colorNums, Finset.mem_insert, Finset.mem_singleton] at hx
  rcases hx with rfl | rfl | rfl | rfl <;> decide

lemma div23_injOn_color : Set.InjOn (fun x : ℕ => x / 23) ↑colorNums := by
  apply Finset.card_image_iff.mp
  decide

def smoothPart (S : Finset ℕ) : Finset ℕ := S.filter (· ∈ smoothFinset)
def colorPart (S : Finset ℕ) : Finset ℕ := S.filter (· ∈ colorNums)
def restPart (S : Finset ℕ) : Finset ℕ :=
  S.filter fun x => x ∉ smoothFinset ∧ x ∉ colorNums
def cofPart (S : Finset ℕ) : Finset ℕ := (colorPart S).image (· / 23)
def coord (S : Finset ℕ) : ℕ × ℕ :=
  (∑ n ∈ smoothPart S, expPair n) + qC (cofPart S)
def bVal (S : Finset ℕ) : ℕ := (∑ y ∈ restPart S, expPair y).2

lemma smoothPart_subset (S : Finset ℕ) : smoothPart S ⊆ smoothFinset := by
  intro x hx
  exact (Finset.mem_filter.mp hx).2

lemma restPart_subset (S : Finset ℕ) (hS : S ⊆ Finset.Icc 1 114) :
    restPart S ⊆ nonSmoothFinset := by
  intro x hx
  have hx' := Finset.mem_filter.mp hx
  exact Finset.mem_filter.mpr ⟨hS hx'.1, hx'.2⟩

lemma cofPart_subset (S : Finset ℕ) : cofPart S ⊆ cofNums := by
  intro c hc
  rcases Finset.mem_image.mp hc with ⟨x, hx, rfl⟩
  exact div23_mem_cof (Finset.mem_filter.mp hx).2

lemma cofPart_card (S : Finset ℕ) : (cofPart S).card = (colorPart S).card := by
  apply Finset.card_image_of_injOn
  intro x hx y hy h
  exact div23_injOn_color (Finset.mem_filter.mp hx).2 (Finset.mem_filter.mp hy).2 h

lemma prod_colorPart (S : Finset ℕ) :
    (∏ x ∈ colorPart S, x) = 23 ^ (cofPart S).card * ∏ c ∈ cofPart S, c := by
  let C := colorPart S
  have hcolor : ∀ x ∈ C, x ∈ colorNums := fun x hx => (Finset.mem_filter.mp hx).2
  have hprod : (∏ x ∈ C, x) = ∏ x ∈ C, (23 * (x / 23)) := by
    apply Finset.prod_congr rfl
    intro x hx
    exact color_div (hcolor x hx)
  have hinj : Set.InjOn (fun x : ℕ => x / 23) ↑C := by
    intro x hx y hy h
    exact div23_injOn_color (hcolor x hx) (hcolor y hy) h
  have hcard : (cofPart S).card = C.card := Finset.card_image_of_injOn hinj
  change (∏ x ∈ C, x) = 23 ^ (cofPart S).card * ∏ c ∈ cofPart S, c
  calc
    (∏ x ∈ C, x) = (∏ x ∈ C, 23) * (∏ x ∈ C, x / 23) := by
      rw [hprod, Finset.prod_mul_distrib]
    _ = 23 ^ C.card * (∏ x ∈ C, x / 23) := by rw [Finset.prod_const]
    _ = 23 ^ (cofPart S).card * (∏ c ∈ cofPart S, c) := by
      rw [hcard]
      congr 1
      simpa [cofPart, C] using
        (Finset.prod_image (f := fun x : ℕ => x) hinj).symm

lemma prod_partition (S : Finset ℕ) :
    (∏ x ∈ S, x) = (∏ x ∈ smoothPart S, x) * (∏ x ∈ colorPart S, x) *
      (∏ x ∈ restPart S, x) := by
  have hS : S = (smoothPart S ∪ colorPart S) ∪ restPart S := by
    ext x
    simp only [smoothPart, colorPart, restPart, Finset.mem_filter, Finset.mem_union]
    by_cases hs : x ∈ smoothFinset <;> by_cases hc : x ∈ colorNums <;> simp [hs, hc]
  have hd1 : Disjoint (smoothPart S) (colorPart S) := by
    rw [Finset.disjoint_left]
    intro x hx hc
    exact Finset.disjoint_left.mp smooth_disjoint_color
      (Finset.mem_filter.mp hx).2 (Finset.mem_filter.mp hc).2
  have hd2 : Disjoint (smoothPart S ∪ colorPart S) (restPart S) := by
    rw [Finset.disjoint_left]
    intro x hx hr
    rcases Finset.mem_union.mp hx with hs | hc
    · exact (Finset.mem_filter.mp hr).2.1 (Finset.mem_filter.mp hs).2
    · exact (Finset.mem_filter.mp hr).2.2 (Finset.mem_filter.mp hc).2
  calc
    (∏ x ∈ S, x) = ∏ x ∈ (smoothPart S ∪ colorPart S) ∪ restPart S, x :=
      congrArg (fun T : Finset ℕ => ∏ x ∈ T, x) hS
    _ = _ := by rw [Finset.prod_union hd2, Finset.prod_union hd1]

lemma prod_eq_decomp (S : Finset ℕ) (_hS : S ⊆ Finset.Icc 1 114) :
    let T := smoothPart S
    let C := cofPart S
    let Y := restPart S
    let p := (∑ n ∈ T, expPair n) + qC C
    (∏ x ∈ S, x) = 23 ^ C.card * 2 ^ p.1 * 3 ^ p.2 * (∏ y ∈ Y, y) := by
  dsimp only
  have hT : smoothPart S ⊆ smoothFinset := smoothPart_subset S
  have hC : cofPart S ⊆ cofNums := cofPart_subset S
  rw [prod_partition, prod_smooth_eq hT, prod_colorPart, prod_cof_eq hC]
  simp only [Prod.fst_add, Prod.snd_add, pow_add]
  ring

lemma exponent_eq_card (u e : ℕ) (S : Finset ℕ) (hu : ¬ 23 ∣ u)
    (hS : S ⊆ Finset.Icc 1 114) (hrep : (∏ x ∈ S, x) = 23 ^ e * u) :
    e = (cofPart S).card := by
  have hne : ∀ x ∈ S, x ≠ 0 := by
    intro x hx
    have hx' := Finset.mem_Icc.mp (hS hx)
    omega
  have hprodne : (∏ x ∈ S, x) ≠ 0 := Finset.prod_ne_zero_iff.mpr hne
  have hu0 : u ≠ 0 := by
    intro hu0
    apply hprodne
    rw [hrep, hu0]
    simp
  have hfacL : (23 ^ e * u).factorization 23 = e := by
    rw [Nat.factorization_mul (by positivity) hu0, Nat.factorization_pow,
      Finsupp.add_apply, Nat.Prime.factorization (by norm_num : Nat.Prime 23),
      Nat.factorization_eq_zero_of_not_dvd hu]
    simp
  have hsum : (∑ x ∈ S, x.factorization 23) = (colorPart S).card := by
    rw [← Finset.sum_filter_add_sum_filter_not S (· ∈ colorNums)]
    change (∑ x ∈ colorPart S, x.factorization 23) +
      (∑ x ∈ S.filter (· ∉ colorNums), x.factorization 23) = (colorPart S).card
    have h1 : (∑ x ∈ colorPart S, x.factorization 23) = (colorPart S).card := by
      calc
        (∑ x ∈ colorPart S, x.factorization 23) = ∑ _x ∈ colorPart S, 1 := by
          apply Finset.sum_congr rfl
          intro x hx
          exact factorization_color (Finset.mem_filter.mp hx).2
        _ = (colorPart S).card := by simp
    have h0 : (∑ x ∈ S.filter (· ∉ colorNums), x.factorization 23) = 0 := by
      apply Finset.sum_eq_zero
      intro x hx
      have hx' := Finset.mem_filter.mp hx
      exact factorization_not_color (hS hx'.1) hx'.2
    rw [h1, h0, add_zero]
  have hfacR : (∏ x ∈ S, x).factorization 23 = (cofPart S).card := by
    rw [Nat.factorization_prod hne, Finsupp.finset_sum_apply]
    rw [hsum, cofPart_card]
  calc
    e = (23 ^ e * u).factorization 23 := hfacL.symm
    _ = (∏ x ∈ S, x).factorization 23 :=
      congrArg (fun n : ℕ => n.factorization 23) hrep.symm
    _ = (cofPart S).card := hfacR

lemma residual_eq (u e : ℕ) (S : Finset ℕ) (hu : ¬ 23 ∣ u)
    (hS : S ⊆ Finset.Icc 1 114) (hrep : (∏ x ∈ S, x) = 23 ^ e * u) :
    let T := smoothPart S
    let C := cofPart S
    let Y := restPart S
    let p := (∑ n ∈ T, expPair n) + qC C
    u = 2 ^ p.1 * 3 ^ p.2 * (∏ y ∈ Y, y) := by
  dsimp only
  have he : e = (cofPart S).card := exponent_eq_card u e S hu hS hrep
  have hdecomp := prod_eq_decomp S hS
  apply Nat.eq_of_mul_eq_mul_left (by positivity : 0 < 23 ^ (cofPart S).card)
  calc
    23 ^ (cofPart S).card * u = ∏ x ∈ S, x := by rw [← he]; exact hrep.symm
    _ = 23 ^ (cofPart S).card *
        (2 ^ ((∑ n ∈ smoothPart S, expPair n) + qC (cofPart S)).1 *
          3 ^ ((∑ n ∈ smoothPart S, expPair n) + qC (cofPart S)).2 *
            (∏ y ∈ restPart S, y)) := by
      rw [hdecomp]
      ring

lemma v3_u_eq (u e : ℕ) (S : Finset ℕ) (hu : ¬ 23 ∣ u)
    (hS : S ⊆ Finset.Icc 1 114) (hrep : (∏ x ∈ S, x) = 23 ^ e * u) :
    u.factorization 3 = (coord S).2 + bVal S := by
  have hYne : ∀ y ∈ restPart S, y ≠ 0 := by
    intro y hy
    have hy' := Finset.mem_Icc.mp (hS (Finset.mem_filter.mp hy).1)
    omega
  have hprodFac : (∏ y ∈ restPart S, y).factorization 3 = bVal S := by
    rw [Nat.factorization_prod hYne, Finsupp.finset_sum_apply]
    unfold bVal
    rw [Prod.snd_sum]
    apply Finset.sum_congr rfl
    intro y hy
    exact (v3_eq y).symm
  have huEq := residual_eq u e S hu hS hrep
  dsimp only at huEq
  rw [huEq]
  have hN0 : (∏ y ∈ restPart S, y) ≠ 0 := Finset.prod_ne_zero_iff.mpr hYne
  have h23 : 2 ^ ((∑ n ∈ smoothPart S, expPair n) + qC (cofPart S)).1 *
      3 ^ ((∑ n ∈ smoothPart S, expPair n) + qC (cofPart S)).2 ≠ 0 := by positivity
  rw [Nat.factorization_mul h23 hN0,
    Nat.factorization_mul (by positivity) (by positivity),
    Nat.factorization_pow, Nat.factorization_pow,
    Finsupp.add_apply, Finsupp.add_apply,
    Nat.Prime.factorization (by norm_num : Nat.Prime 2),
    Nat.Prime.factorization (by norm_num : Nat.Prime 3), hprodFac]
  simp [coord, bVal, Prod.snd_add]

lemma coord_bounds_S (S : Finset ℕ) (_hS : S ⊆ Finset.Icc 1 114) :
    (coord S).1 ≤ 48 ∧ (coord S).2 ≤ 28 :=
  coord_bounds (smoothPart_subset S) (cofPart_subset S)

lemma bVal_bound (S : Finset ℕ) (hS : S ⊆ Finset.Icc 1 114) : bVal S ≤ 27 :=
  nonsmooth_bound (restPart_subset S hS)

lemma exists_subset_of_testBit_reachNums (l : List ℕ) (hl : l.Nodup) {m : ℕ}
    (h : (reachNums l).testBit m = true) :
    ∃ T : Finset ℕ, T ⊆ l.toFinset ∧ idx (∑ n ∈ T, expPair n) = m := by
  induction l generalizing m with
  | nil =>
    have h' : (2 ^ 0 : ℕ).testBit m = true := h
    have hm : m = 0 := by
      rw [Nat.testBit_two_pow] at h'
      have hm0 : 0 = m := by simpa using h'.symm
      exact hm0.symm
    refine ⟨∅, by simp, ?_⟩
    simp [idx, hm]
  | cons a l ih =>
    have hl' := List.nodup_cons.mp hl
    rw [reachNums, Nat.testBit_or, Bool.or_eq_true] at h
    rcases h with h | h
    · obtain ⟨T, hT, hidx⟩ := ih hl'.2 h
      refine ⟨T, ?_, hidx⟩
      intro x hx
      rw [List.toFinset_cons]
      exact Finset.mem_insert_of_mem (hT hx)
    · rw [Nat.testBit_shiftLeft] at h
      have hparts : idx (expPair a) ≤ m ∧
          (reachNums l).testBit (m - idx (expPair a)) = true := by simpa using h
      obtain ⟨T, hT, hidx⟩ := ih hl'.2 hparts.2
      have haT : a ∉ T := by
        intro ha
        have ha' : a ∈ l := by simpa using hT ha
        exact hl'.1 ha'
      refine ⟨insert a T, ?_, ?_⟩
      · intro x hx
        rw [List.toFinset_cons]
        rcases Finset.mem_insert.mp hx with rfl | hx
        · exact Finset.mem_insert_self _ _
        · exact Finset.mem_insert_of_mem (hT hx)
      · rw [Finset.sum_insert haT, idx_add, hidx]
        omega

lemma idx_inj {p q : ℕ × ℕ} (hp : p.2 < 32) (hq : q.2 < 32)
    (h : idx p = idx q) : p = q := by
  have hb : p.2 = q.2 := by
    have hm := congrArg (fun n : ℕ => n % 32) h
    simpa [idx, Nat.mul_add_mod', Nat.mod_eq_of_lt hp, Nat.mod_eq_of_lt hq] using hm
  have ha : p.1 = q.1 := by
    simp [idx] at h
    omega
  exact Prod.ext ha hb

lemma qC_bounds {C : Finset ℕ} (hC : C ⊆ cofNums) :
    (qC C).1 ≤ 3 ∧ (qC C).2 ≤ 1 := by
  have h2 : (qC C).1 ≤ 3 := by
    calc
      (qC C).1 = ∑ c ∈ C, (cofExp c).1 := by simp [qC, Prod.fst_sum]
      _ ≤ ∑ c ∈ cofNums, (cofExp c).1 := Finset.sum_le_sum_of_subset hC
      _ = (qC cofNums).1 := by simp [qC, Prod.fst_sum]
      _ = 3 := by rw [cof_sum]
  have h3 : (qC C).2 ≤ 1 := by
    calc
      (qC C).2 = ∑ c ∈ C, (cofExp c).2 := by simp [qC, Prod.snd_sum]
      _ ≤ ∑ c ∈ cofNums, (cofExp c).2 := Finset.sum_le_sum_of_subset hC
      _ = (qC cofNums).2 := by simp [qC, Prod.snd_sum]
      _ = 1 := by rw [cof_sum]
  exact ⟨h2, h3⟩

lemma exists_smooth_of_shifted_bit {A B : ℕ} {C : Finset ℕ}
    (hC : C ⊆ cofNums) (hB : B ≤ 28)
    (hbit : (RLit <<< idx (qC C)).testBit (idx (A,B)) = true) :
    ∃ T : Finset ℕ, T ⊆ smoothFinset ∧
      (∑ n ∈ T, expPair n) + qC C = (A,B) := by
  rw [RLit_eq, Nat.testBit_shiftLeft] at hbit
  have hparts : idx (qC C) ≤ idx (A,B) ∧
      (reachNums smoothNums).testBit (idx (A,B) - idx (qC C)) = true := by simpa using hbit
  obtain ⟨T, hT, hidx⟩ :=
    exists_subset_of_testBit_reachNums smoothNums smoothNums_nodup hparts.2
  have hTs : T ⊆ smoothFinset := hT
  refine ⟨T, hTs, ?_⟩
  have hidxadd : idx ((∑ n ∈ T, expPair n) + qC C) = idx (A,B) := by
    rw [idx_add, hidx]
    omega
  apply idx_inj ?_ ?_ hidxadd
  · have hb := coord_bounds hTs hC
    dsimp only at hb
    omega
  · omega

def colorFromCof (C : Finset ℕ) : Finset ℕ := C.image (fun c => 23 * c)

lemma colorFromCof_subset_color {C : Finset ℕ} (hC : C ⊆ cofNums) :
    colorFromCof C ⊆ colorNums := by
  intro x hx
  rcases Finset.mem_image.mp hx with ⟨c, hc, rfl⟩
  have hc' := hC hc
  simp [cofNums] at hc'
  rcases hc' with rfl | rfl | rfl | rfl <;> simp [colorNums]

lemma prod_colorFromCof (C : Finset ℕ) :
    (∏ x ∈ colorFromCof C, x) = 23 ^ C.card * ∏ c ∈ C, c := by
  have hinj : Set.InjOn (fun c : ℕ => 23 * c) ↑C := by
    intro c hc d hd h
    exact Nat.eq_of_mul_eq_mul_left (by decide : 0 < 23) h
  rw [colorFromCof, Finset.prod_image (f := fun x : ℕ => x) hinj,
    Finset.prod_mul_distrib, Finset.prod_const]

lemma rep_of_mask_bit (u e k : ℕ) (S : Finset ℕ) (hu : ¬ 23 ∣ u)
    (hS : S ⊆ Finset.Icc 1 114) (hrep : (∏ x ∈ S, x) = 23 ^ e * u)
    (hk : (maskAt (coord S).1 (coord S).2).testBit k = true) :
    ∃ S' : Finset ℕ, S' ⊆ Finset.Icc 1 114 ∧ (∏ x ∈ S', x) = 23 ^ k * u := by
  obtain ⟨C, hClist, hcard, hshift⟩ :=
    exists_color_of_testBit_maskAt (A := (coord S).1) (B := (coord S).2) hk
  have hC : C ⊆ cofNums := by
    have hmem : C ∈ colorChoices.toFinset := List.mem_toFinset.mpr hClist
    have hp : C ∈ cofNums.powerset := by rwa [colorChoices_toFinset] at hmem
    exact Finset.mem_powerset.mp hp
  have hB : (coord S).2 ≤ 28 := (coord_bounds_S S hS).2
  obtain ⟨T, hT, hcoord⟩ := exists_smooth_of_shifted_bit hC hB hshift
  let Y := restPart S
  let D := colorFromCof C
  let S' := (T ∪ D) ∪ Y
  have hTrange : T ⊆ Finset.Icc 1 114 := hT.trans smooth_subset_range
  have hDrange : D ⊆ Finset.Icc 1 114 :=
    (colorFromCof_subset_color hC).trans color_subset_range
  have hYrange : Y ⊆ Finset.Icc 1 114 := (Finset.filter_subset _ _).trans hS
  have hS' : S' ⊆ Finset.Icc 1 114 := by
    intro x hx
    rcases Finset.mem_union.mp hx with hx | hx
    · rcases Finset.mem_union.mp hx with hx | hx
      · exact hTrange hx
      · exact hDrange hx
    · exact hYrange hx
  have hdTD : Disjoint T D := by
    rw [Finset.disjoint_left]
    intro x hx hd
    exact Finset.disjoint_left.mp smooth_disjoint_color (hT hx)
      (colorFromCof_subset_color hC hd)
  have hdY : Disjoint (T ∪ D) Y := by
    rw [Finset.disjoint_left]
    intro x hx hy
    have hy' := Finset.mem_filter.mp hy
    rcases Finset.mem_union.mp hx with hx | hx
    · exact hy'.2.1 (hT hx)
    · exact hy'.2.2 (colorFromCof_subset_color hC hx)
  have hprod : (∏ x ∈ S', x) =
      23 ^ C.card * 2 ^ (coord S).1 * 3 ^ (coord S).2 * (∏ y ∈ Y, y) := by
    have hc1 : (∑ n ∈ T, expPair n).1 + (qC C).1 = (coord S).1 := by
      have h := congrArg Prod.fst hcoord
      simpa [Prod.fst_add, coord] using h
    have hc2 : (∑ n ∈ T, expPair n).2 + (qC C).2 = (coord S).2 := by
      have h := congrArg Prod.snd hcoord
      simpa [Prod.snd_add, coord] using h
    dsimp only [S', D, Y]
    rw [Finset.prod_union hdY, Finset.prod_union hdTD,
      prod_smooth_eq hT, prod_colorFromCof, prod_cof_eq hC]
    rw [← hc1, ← hc2, pow_add, pow_add]
    ring
  have huEq := residual_eq u e S hu hS hrep
  dsimp only at huEq
  change u = 2 ^ (coord S).1 * 3 ^ (coord S).2 * (∏ y ∈ restPart S, y) at huEq
  refine ⟨S', hS', ?_⟩
  rw [hprod, hcard, huEq]
  ring

lemma maskAt_bit_of_rep (u e : ℕ) (S : Finset ℕ) (hu : ¬ 23 ∣ u)
    (hS : S ⊆ Finset.Icc 1 114) (hrep : (∏ x ∈ S, x) = 23 ^ e * u) :
    (maskAt (coord S).1 (coord S).2).testBit e = true := by
  have he : e = (cofPart S).card := exponent_eq_card u e S hu hS hrep
  have hb := maskAt_testBit_of_subset (smoothPart_subset S) (cofPart_subset S)
  simpa [coord, he] using hb

def maskValues : List ℕ := [3,7,15,31,6,14,30,12,28,24]
def maskVal (i : Fin maskValues.length) : ℕ := maskValues.get i

def compatBool (m n : ℕ) : Bool :=
  (List.finRange 5).any fun i =>
    (m.testBit i.val && n.testBit i.val) ||
    (m.testBit i.val && n.testBit (i.val + 1)) ||
    (m.testBit (i.val + 1) && n.testBit i.val)

lemma mask_mem_values_of_bit {A B k : ℕ} (hA : A ≤ 48) (hB : B ≤ 28)
    (hk : (maskAt A B).testBit k = true) : maskAt A B ∈ maskValues := by
  have ht := mask_mem_types ⟨A, by omega⟩ ⟨B, by omega⟩
  have hnz : maskAt A B ≠ 0 := by intro h; rw [h] at hk; simp at hk
  simpa [maskValues, hnz] using ht

lemma compatBool_of_not_extreme_finite :
    ∀ i j : Fin maskValues.length,
      ¬ (maskVal i = 3 ∧ maskVal j = 24) →
      ¬ (maskVal i = 24 ∧ maskVal j = 3) →
      compatBool (maskVal i) (maskVal j) = true := by decide

lemma bit_between_finite :
    ∀ (i j : Fin maskValues.length) (a b c : Fin 5),
      (maskVal i).testBit a.val = true →
      (maskVal j).testBit c.val = true →
      a ≤ b → b ≤ c →
      compatBool (maskVal i) (maskVal j) = true →
      (maskVal i).testBit b.val = true ∨ (maskVal j).testBit b.val = true := by decide

theorem prime_power_subset_product_exponents_23_114 (u : ℕ) (hu : ¬ 23 ∣ u) :
    Set.OrdConnected {e : ℕ | ∃ S : Finset ℕ, S ⊆ Finset.Icc 1 114 ∧ ∏ x ∈ S, x = 23 ^ e * u} := by
  rw [Set.ordConnected_iff]
  intro a ha c hc hac
  intro b hb
  change a ≤ b ∧ b ≤ c at hb
  rcases ha with ⟨S, hS, hrep⟩
  rcases hc with ⟨T, hT, hrepT⟩
  have hbA := maskAt_bit_of_rep u a S hu hS hrep
  have hbC := maskAt_bit_of_rep u c T hu hT hrepT
  have hboundsS := coord_bounds_S S hS
  have hboundsT := coord_bounds_S T hT
  have hm := mask_mem_values_of_bit hboundsS.1 hboundsS.2 hbA
  have hn := mask_mem_values_of_bit hboundsT.1 hboundsT.2 hbC
  obtain ⟨i, hi⟩ := List.mem_iff_get.mp hm
  obtain ⟨j, hj⟩ := List.mem_iff_get.mp hn
  have hi' : maskVal i = maskAt (coord S).1 (coord S).2 := hi
  have hj' : maskVal j = maskAt (coord T).1 (coord T).2 := hj
  have hvS := v3_u_eq u a S hu hS hrep
  have hvT := v3_u_eq u c T hu hT hrepT
  have heq : (coord S).2 + bVal S = (coord T).2 + bVal T := hvS.symm.trans hvT
  have hbS := bVal_bound S hS
  have hbT := bVal_bound T hT
  have hnot01 : ¬ (maskVal i = 3 ∧ maskVal j = 24) := by
    rintro ⟨hi3, hj24⟩
    have hS01 := mask_extreme01 ⟨(coord S).1, by omega⟩ ⟨(coord S).2, by omega⟩
      (hi'.symm.trans hi3)
    have hT34 := mask_extreme34 ⟨(coord T).1, by omega⟩ ⟨(coord T).2, by omega⟩
      (hj'.symm.trans hj24)
    have hBS : (coord S).2 = 0 := by simpa using congrArg Fin.val hS01.2
    have hBT : (coord T).2 = 28 := by simpa using congrArg Fin.val hT34.2
    rw [hBS, hBT] at heq
    omega
  have hnot34 : ¬ (maskVal i = 24 ∧ maskVal j = 3) := by
    rintro ⟨hi24, hj3⟩
    have hS34 := mask_extreme34 ⟨(coord S).1, by omega⟩ ⟨(coord S).2, by omega⟩
      (hi'.symm.trans hi24)
    have hT01 := mask_extreme01 ⟨(coord T).1, by omega⟩ ⟨(coord T).2, by omega⟩
      (hj'.symm.trans hj3)
    have hBS : (coord S).2 = 28 := by simpa using congrArg Fin.val hS34.2
    have hBT : (coord T).2 = 0 := by simpa using congrArg Fin.val hT01.2
    rw [hBS, hBT] at heq
    omega
  have hcomp := compatBool_of_not_extreme_finite i j hnot01 hnot34
  have ha4 : a ≤ 4 := by
    have he := exponent_eq_card u a S hu hS hrep
    rw [he]
    have hcard := Finset.card_le_card (cofPart_subset S)
    have hcof : cofNums.card = 4 := by decide
    omega
  have hc4 : c ≤ 4 := by
    have he := exponent_eq_card u c T hu hT hrepT
    rw [he]
    have hcard := Finset.card_le_card (cofPart_subset T)
    have hcof : cofNums.card = 4 := by decide
    omega
  have hb4 : b ≤ 4 := by omega
  let aF : Fin 5 := ⟨a, by omega⟩
  let bF : Fin 5 := ⟨b, by omega⟩
  let cF : Fin 5 := ⟨c, by omega⟩
  have haF : (maskVal i).testBit aF.val = true := by
    rw [hi']
    exact hbA
  have hcF : (maskVal j).testBit cF.val = true := by
    rw [hj']
    exact hbC
  have habF : aF ≤ bF := by simpa [aF, bF] using hb.1
  have hbcF : bF ≤ cF := by simpa [bF, cF] using hb.2
  have hres := bit_between_finite i j aF bF cF haF hcF habF hbcF hcomp
  rcases hres with hres | hres
  · apply rep_of_mask_bit u a b S hu hS hrep
    rw [hi'] at hres
    exact hres
  · apply rep_of_mask_bit u c b T hu hT hrepT
    rw [hj'] at hres
    exact hres
```