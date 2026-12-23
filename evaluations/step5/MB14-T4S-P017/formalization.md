```lean
open MeasureTheory ProbabilityTheory

lemma beta_eq_intervalIntegral (a b : ℝ) (ha : 0 < a) (hb : 0 < b) :
    beta a b = ∫ x in 0..1, x ^ (a - 1) * (1 - x) ^ (b - 1) := by
  rw [beta_eq_betaIntegralReal a b ha hb, Complex.betaIntegral.eq_1]
  rw [intervalIntegral.integral_of_le (by norm_num : (0 : ℝ) ≤ 1)]
  have hi : IntegrableOn
      (fun x : ℝ => (x : ℂ) ^ ((a : ℂ) - 1) * (1 - (x : ℂ)) ^ ((b : ℂ) - 1))
      (Set.Ioc 0 1) volume :=
    (Complex.betaIntegral_convergent (by simpa using ha) (by simpa using hb)).1
  have hre := integral_re hi
  simp only [RCLike.re_to_complex] at hre
  rw [← hre, intervalIntegral.integral_of_le (by norm_num : (0 : ℝ) ≤ 1)]
  apply setIntegral_congr_fun measurableSet_Ioc
  intro x hx
  have hx0 : 0 ≤ x := le_of_lt hx.1
  have hx1 : 0 ≤ 1 - x := sub_nonneg.mpr hx.2
  have hp1 : (x : ℂ) ^ ((a : ℂ) - 1) = (x ^ (a - 1) : ℝ) := by
    calc
      (x : ℂ) ^ ((a : ℂ) - 1) = (x : ℂ) ^ ((a - 1 : ℝ) : ℂ) := by
        congr 1
        norm_cast
      _ = (x ^ (a - 1) : ℝ) := (Complex.ofReal_cpow hx0 (a - 1)).symm
  have hp2 : (1 - (x : ℂ)) ^ ((b : ℂ) - 1) = ((1 - x) ^ (b - 1) : ℝ) := by
    calc
      (1 - (x : ℂ)) ^ ((b : ℂ) - 1) =
          ((1 - x : ℝ) : ℂ) ^ ((b - 1 : ℝ) : ℂ) := by
        congr 1 <;> norm_cast
      _ = ((1 - x) ^ (b - 1) : ℝ) := (Complex.ofReal_cpow hx1 (b - 1)).symm
  dsimp only
  rw [hp1, hp2]
  simp

lemma betaPDFReal_nonneg {a b x : ℝ} (ha : 0 < a) (hb : 0 < b) :
    0 ≤ betaPDFReal a b x := by
  rw [betaPDFReal.eq_1]
  split_ifs with hx
  · have hbpos : 0 < beta a b := beta_pos ha hb
    have hx0 : 0 ≤ x := le_of_lt hx.1
    have hx1 : 0 ≤ 1 - x := sub_nonneg.mpr hx.2.le
    positivity
  · rfl

lemma beta_moment_integral (a b : ℝ) (ha : 0 < a) (hb : 0 < b) (n : ℕ) :
    (∫ x, x ^ n ∂betaMeasure a b) = beta (a + n) b / beta a b := by
  rw [betaMeasure.eq_1]
  change (∫ x, x ^ n ∂volume.withDensity
    (fun x => ENNReal.ofReal (betaPDFReal a b x))) = _
  rw [integral_withDensity_eq_integral_toReal_smul
    ((measurable_betaPDFReal a b).ennreal_ofReal)
    (Filter.Eventually.of_forall (fun _ => ENNReal.ofReal_lt_top))]
  simp only [smul_eq_mul, ENNReal.toReal_ofReal (betaPDFReal_nonneg ha hb)]
  have hzero : ∀ᵐ (x : ℝ) ∂volume,
      x ∉ Set.Ioo (0 : ℝ) 1 → betaPDFReal a b x * x ^ n = 0 := by
    filter_upwards [] with x hx
    rw [betaPDFReal.eq_1]
    split_ifs with h
    · exact (hx h).elim
    · simp
  rw [← setIntegral_eq_integral_of_ae_compl_eq_zero hzero]
  rw [setIntegral_congr_fun measurableSet_Ioo (fun x hx => by
    simp only [Set.mem_Ioo] at hx
    rw [betaPDFReal.eq_1, if_pos hx])]
  have hconst : (∫ x in Set.Ioo (0 : ℝ) 1,
      1 / beta a b * x ^ (a - 1) * (1 - x) ^ (b - 1) * x ^ n) =
      (1 / beta a b) * ∫ x in Set.Ioo (0 : ℝ) 1,
        x ^ (a - 1) * (1 - x) ^ (b - 1) * x ^ n := by
    rw [← integral_const_mul]
    apply setIntegral_congr_fun measurableSet_Ioo
    intro x hx
    ring
  rw [hconst]
  have hcomb : (∫ x in Set.Ioo (0 : ℝ) 1,
      x ^ (a - 1) * (1 - x) ^ (b - 1) * x ^ n) =
      ∫ x in Set.Ioo (0 : ℝ) 1,
        x ^ (a + n - 1) * (1 - x) ^ (b - 1) := by
    apply setIntegral_congr_fun measurableSet_Ioo
    intro x hx
    calc
      x ^ (a - 1) * (1 - x) ^ (b - 1) * x ^ n =
          (x ^ (a - 1) * x ^ n) * (1 - x) ^ (b - 1) := by ring
      _ = x ^ ((a - 1) + n) * (1 - x) ^ (b - 1) := by
        rw [Real.rpow_add hx.1]
        simp only [Real.rpow_natCast]
      _ = x ^ (a + n - 1) * (1 - x) ^ (b - 1) := by
        congr 2
        ring
  rw [hcomb, ← integral_Ioc_eq_integral_Ioo,
    ← intervalIntegral.integral_of_le (by norm_num : (0 : ℝ) ≤ 1),
    ← beta_eq_intervalIntegral (a + n) b (by positivity) hb]
  ring

lemma beta_moment_zero (a b : ℝ) (ha : 0 < a) (hb : 0 < b) :
    (∫ x, x ^ (0 : ℕ) ∂betaMeasure a b) = 1 := by
  rw [beta_moment_integral a b ha hb]
  simpa using (div_self (beta_pos ha hb).ne')

lemma beta_recurrence (a b : ℝ) (ha : 0 < a) (hb : 0 < b) :
    beta (a + 1) b = a / (a + b) * beta a b := by
  have hga : Real.Gamma a ≠ 0 := (Real.Gamma_pos_of_pos ha).ne'
  have hgb : Real.Gamma b ≠ 0 := (Real.Gamma_pos_of_pos hb).ne'
  have hgab : Real.Gamma (a + b) ≠ 0 :=
    (Real.Gamma_pos_of_pos (add_pos ha hb)).ne'
  have hg : Real.Gamma (a + 1 + b) = (a + b) * Real.Gamma (a + b) := by
    convert Real.Gamma_add_one (s := a + b) (by positivity) using 1 <;> ring
  rw [beta.eq_1, beta.eq_1, Real.Gamma_add_one ha.ne', hg]
  field_simp

lemma beta_moment_succ (a b : ℝ) (ha : 0 < a) (hb : 0 < b) (n : ℕ) :
    (∫ x, x ^ (n + 1) ∂betaMeasure a b) =
      (a + n) / (a + b + n) * (∫ x, x ^ n ∂betaMeasure a b) := by
  rw [beta_moment_integral a b ha hb (n + 1), beta_moment_integral a b ha hb n]
  have hrec := beta_recurrence (a + n) b (by positivity) hb
  rw [show a + (n + 1 : ℕ) = a + n + 1 by push_cast; ring, hrec]
  have hbeta : beta a b ≠ 0 := (beta_pos ha hb).ne'
  field_simp
  ring

lemma iterated_integral_mul_pow_factor (μ₁ μ₂ μ₃ μ₄ : Measure ℝ) (n : ℕ) :
    (∫ b₁, ∫ b₂, ∫ b₃, ∫ b₄, (b₁ * b₂ * b₃ * b₄) ^ n
      ∂μ₁ ∂μ₂ ∂μ₃ ∂μ₄) =
    (∫ b₁, b₁ ^ n ∂μ₁) * (∫ b₂, b₂ ^ n ∂μ₂) *
      (∫ b₃, b₃ ^ n ∂μ₃) * (∫ b₄, b₄ ^ n ∂μ₄) := by
  simp only [mul_pow]
  calc
    _ = ∫ b₁, ∫ b₂, ∫ b₃,
        ((b₁ ^ n * b₂ ^ n) * b₃ ^ n) * (∫ b₄, b₄ ^ n ∂μ₁)
        ∂μ₂ ∂μ₃ ∂μ₄ := by
      apply integral_congr_ae (μ := μ₄)
      filter_upwards [] with b₁
      apply integral_congr_ae (μ := μ₃)
      filter_upwards [] with b₂
      apply integral_congr_ae (μ := μ₂)
      filter_upwards [] with b₃
      exact integral_const_mul (((b₁ ^ n * b₂ ^ n) * b₃ ^ n)) (fun b₄ : ℝ => b₄ ^ n)
    _ = ∫ b₁, ∫ b₂,
        (b₁ ^ n * b₂ ^ n) * ((∫ b₃, b₃ ^ n ∂μ₂) * (∫ b₄, b₄ ^ n ∂μ₁))
        ∂μ₃ ∂μ₄ := by
      apply integral_congr_ae (μ := μ₄)
      filter_upwards [] with b₁
      apply integral_congr_ae (μ := μ₃)
      filter_upwards [] with b₂
      calc
        (∫ b₃, ((b₁ ^ n * b₂ ^ n) * b₃ ^ n) * (∫ b₄, b₄ ^ n ∂μ₁) ∂μ₂) =
            ∫ b₃, (b₁ ^ n * b₂ ^ n) *
              (b₃ ^ n * (∫ b₄, b₄ ^ n ∂μ₁)) ∂μ₂ := by
          apply integral_congr_ae (μ := μ₂)
          filter_upwards [] with b₃
          ring
        _ = (b₁ ^ n * b₂ ^ n) *
            (∫ b₃, b₃ ^ n * (∫ b₄, b₄ ^ n ∂μ₁) ∂μ₂) :=
          integral_const_mul _ _
        _ = _ := by rw [integral_mul_const]
    _ = ∫ b₁, b₁ ^ n * ((∫ b₂, b₂ ^ n ∂μ₃) *
        ((∫ b₃, b₃ ^ n ∂μ₂) * (∫ b₄, b₄ ^ n ∂μ₁))) ∂μ₄ := by
      apply integral_congr_ae (μ := μ₄)
      filter_upwards [] with b₁
      calc
        (∫ b₂, (b₁ ^ n * b₂ ^ n) *
            ((∫ b₃, b₃ ^ n ∂μ₂) * (∫ b₄, b₄ ^ n ∂μ₁)) ∂μ₃) =
            ∫ b₂, b₁ ^ n * (b₂ ^ n *
              ((∫ b₃, b₃ ^ n ∂μ₂) * (∫ b₄, b₄ ^ n ∂μ₁))) ∂μ₃ := by
          apply integral_congr_ae (μ := μ₃)
          filter_upwards [] with b₂
          ring
        _ = b₁ ^ n * (∫ b₂, b₂ ^ n *
            ((∫ b₃, b₃ ^ n ∂μ₂) * (∫ b₄, b₄ ^ n ∂μ₁)) ∂μ₃) :=
          integral_const_mul _ _
        _ = _ := by rw [integral_mul_const]
    _ = (∫ b₁, b₁ ^ n ∂μ₄) * ((∫ b₂, b₂ ^ n ∂μ₃) *
        ((∫ b₃, b₃ ^ n ∂μ₂) * (∫ b₄, b₄ ^ n ∂μ₁))) := by
      exact integral_mul_const _ (fun b₁ : ℝ => b₁ ^ n)
    _ = _ := by ring

lemma four_moments_closed (n : ℕ) :
    (∫ x, x ^ n ∂betaMeasure (5 / 3) (1 / 3)) *
      (∫ x, x ^ n ∂betaMeasure (4 / 3) (2 / 3)) *
      (∫ x, x ^ n ∂betaMeasure 1 1) *
      (∫ x, x ^ n ∂betaMeasure (1 / 2) 2) =
    (Nat.factorial (3 * n + 3) : ℝ) /
      (27 ^ n * (2 * n + 1 : ℝ) * (2 * n + 2 : ℝ) * (2 * n + 3 : ℝ) *
        (Nat.factorial (n + 1) : ℝ) ^ 3) := by
  induction n with
  | zero =>
      rw [beta_moment_zero (5 / 3) (1 / 3) (by norm_num) (by norm_num),
        beta_moment_zero (4 / 3) (2 / 3) (by norm_num) (by norm_num),
        beta_moment_zero 1 1 (by norm_num) (by norm_num),
        beta_moment_zero (1 / 2) 2 (by norm_num) (by norm_num)]
      norm_num
  | succ n ih =>
      have h1 := beta_moment_succ (5 / 3) (1 / 3) (by norm_num) (by norm_num) n
      have h2 := beta_moment_succ (4 / 3) (2 / 3) (by norm_num) (by norm_num) n
      have h3 := beta_moment_succ 1 1 (by norm_num) (by norm_num) n
      have h4 := beta_moment_succ (1 / 2) 2 (by norm_num) (by norm_num) n
      calc
        _ = (((5 / 3 + n) / (5 / 3 + 1 / 3 + n)) *
              ((4 / 3 + n) / (4 / 3 + 2 / 3 + n)) *
              ((1 + n) / (1 + 1 + n)) *
              ((1 / 2 + n) / (1 / 2 + 2 + n))) *
            ((∫ x, x ^ n ∂betaMeasure (5 / 3) (1 / 3)) *
              (∫ x, x ^ n ∂betaMeasure (4 / 3) (2 / 3)) *
              (∫ x, x ^ n ∂betaMeasure 1 1) *
              (∫ x, x ^ n ∂betaMeasure (1 / 2) 2)) := by
          rw [h1, h2, h3, h4]
          ring
        _ = (((5 / 3 + n) / (5 / 3 + 1 / 3 + n)) *
              ((4 / 3 + n) / (4 / 3 + 2 / 3 + n)) *
              ((1 + n) / (1 + 1 + n)) *
              ((1 / 2 + n) / (1 / 2 + 2 + n))) *
            ((Nat.factorial (3 * n + 3) : ℝ) /
              (27 ^ n * (2 * n + 1 : ℝ) * (2 * n + 2 : ℝ) * (2 * n + 3 : ℝ) *
                (Nat.factorial (n + 1) : ℝ) ^ 3)) := by rw [ih]
        _ = _ := by
          have hfac : (Nat.factorial (3 * (n + 1) + 3) : ℝ) =
              (3 * n + 6 : ℝ) * (3 * n + 5 : ℝ) * (3 * n + 4 : ℝ) *
                (Nat.factorial (3 * n + 3) : ℝ) := by
            rw [show 3 * (n + 1) + 3 = 3 * n + 3 + 1 + 1 + 1 by ring]
            rw [Nat.factorial_succ (3 * n + 5), Nat.factorial_succ (3 * n + 4),
              Nat.factorial_succ (3 * n + 3)]
            push_cast
            ring
          have hfacn : (Nat.factorial (n + 1 + 1) : ℝ) =
              (n + 2 : ℝ) * (Nat.factorial (n + 1) : ℝ) := by
            rw [Nat.factorial_succ (n + 1)]
            push_cast
            ring
          rw [hfac, hfacn, pow_succ]
          push_cast
          have hn2 : (n : ℝ) + 2 ≠ 0 := by positivity
          have hn52 : (n : ℝ) + 5 / 2 ≠ 0 := by positivity
          have h21 : 2 * n + 1 ≠ 0 := by positivity
          have h22 : 2 * n + 2 ≠ 0 := by positivity
          have h23 : 2 * n + 3 ≠ 0 := by positivity
          have hf : (Nat.factorial (n + 1) : ℝ) ≠ 0 := by positivity
          field_simp [hn2, hn52, h21, h22, h23, hf]
          ring

theorem beta_product_moments_factorial (n : ℕ) :
    (∫ b1, ∫ b2, ∫ b3, ∫ b4, (b1*b2*b3*b4)^n
      ∂ProbabilityTheory.betaMeasure (5/3) (1/3) ∂ProbabilityTheory.betaMeasure (4/3) (2/3)
      ∂ProbabilityTheory.betaMeasure 1 1 ∂ProbabilityTheory.betaMeasure (1/2) 2) =
    (Nat.factorial (3*n+3):ℝ)/(27^n*(2*n+1)*(2*n+2)*(2*n+3)*(Nat.factorial (n+1):ℝ)^3) := by
  rw [iterated_integral_mul_pow_factor]
  exact four_moments_closed n
```