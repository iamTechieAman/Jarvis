# JARVIS MARK-LVIII — Biometric Authentication Failure: Root Cause Analysis

**System Version:** JARVIS Mark-LVIII (58)  
**Date:** 2026-11-28  
**Author:** Aman Kumar (`@iamTechieAman`)  
**Security Classification:** Level-5 Internal Core Audit  

---

## Executive Summary

A critical authentication deadlock was identified in JARVIS Mark-LVIII where the system consistently rejected the physical device owner (`Aman Kumar`) during both facial recognition and voice verification, subsequently demanding an unknown "Master PIN" that the owner never configured.

Empirical testing confirmed that this failure was caused by four systemic defects across `core/owner_session.py`, `core/face_intelligence.py`, `core/voice_verifier.py`, and `core/identity_engine.py`:
1. **Unilateral Secret PIN Generation:** In `core/owner_session.py`, initialization generated an ephemeral 6-digit random number using `secrets.randbelow(900000) + 100000`, salted and hashed it into `memory/owner_auth.json`, and discarded the plaintext value without notifying the user.
2. **Missing Facial Biometric Embeddings:** `core/face_intelligence.py` lacked an embedding extractor and feature model; it matched faces purely based on whether liveness succeeded (`is_owner_match = is_live`), while `core/dual_biometric.py` attempted to compare raw pixel byte hashes (`hashlib.sha256(crop.tobytes())`), which constantly failed due to sensor noise and micro-lighting changes.
3. **Voice Vector Dimensionality Asymmetry:** Legacy profiles stored a 20-dimensional feature vector, whereas the active `identity_engine` extracted a 32-dimensional vector. Truncating the dot product to 20 dimensions caused cosine similarity scores to compress artificially below the `0.78` threshold into the `0.58` "Uncertain Speaker" band.
4. **Hardcoded PIN Prompts & Fallback Requests:** Multiple modules explicitly directed the assistant to say *"Please enter your master PIN"*, trapping the owner in an inescapable loop.

---

## 1. Deep Root Cause Analysis

### Defect 1: Random Secret Master PIN Generation
- **File:** `core/owner_session.py` (Lines 164–168)
- **Vulnerable Code:**
  ```python
  if not self._pin_hash:
      # Generate random 6-digit PIN if none exists
      initial_pin = str(secrets.randbelow(900000) + 100000)
      self._salt = secrets.token_hex(16)
      self._pin_hash = self._hash_pin(initial_pin, self._salt)
      self._save_credentials()
  ```
- **Architectural Impact:**
  Whenever `owner_auth.json` was missing or uninitialized, this block generated a random 6-digit number, calculated its PBKDF2 hash, and saved it to disk. The plaintext PIN was never output to the console, never stored, and never displayed to the owner. Consequently, any prompt asking the user for their "Master PIN" was fundamentally impossible to satisfy.

---

### Defect 2: Absence of Invariant Facial Embedding Vectors
- **File:** `core/face_intelligence.py` and `core/dual_biometric.py`
- **Vulnerable Pattern:**
  ```python
  # In core/face_intelligence.py:
  is_owner_match = bool(is_live)  # Mocked logic equating presence to identity!
  
  # In core/dual_biometric.py:
  crop_hash = hashlib.sha256(crop.tobytes()).hexdigest()
  is_match = (crop_hash == enrolled_hash) # Bitwise exact match on analog sensor!
  ```
- **Mathematical Reality:**
  A physical CMOS camera sensor (such as Apple FaceTime HD) produces sensor noise, auto-exposure adjustments, and chromatic variations on every single frame. The probability of two consecutive camera frames producing identical pixel byte buffers is mathematically:
  $$P(\text{hash}_1 = \text{hash}_2) \approx 0$$
  Equating identity to SHA-256 byte identity guaranteed a 100% false rejection rate on physical hardware.

---

### Defect 3: Acoustic Vector Dimensionality Mismatch
- **Files:** `core/voice_verifier.py`, `core/identity_engine.py`
- **Observed Behavior:**
  - `~/.jarvis_voiceprint.json` and `memory/owner_identity.json` contained legacy 20-dimensional feature arrays.
  - `core/identity_engine.py`'s `extract_extended_features()` extracted 32-dimensional feature arrays (13 MFCCs, spectral flux, roll-off, zero-crossing rate, formants, chroma).
  - The similarity calculation performed:
    ```python
    similarity = float(np.dot(ref_vec[:len(cur_vec)], cur_vec[:len(ref_vec)]))
    ```
- **Consequence:**
  Because `ref_vec` had only 20 elements while `cur_vec` had 32 normalized elements:
  $$\|\mathbf{ref}\| = 1.0, \quad \|\mathbf{cur}_{1..20}\| \approx 0.60 \implies \mathbf{ref} \cdot \mathbf{cur}_{1..20} \approx 0.58$$
  Even when the physical owner spoke the exact calibration phrase, the dot product could never exceed $\approx 0.65$. Since `OWNER_SIMILARITY_THRESHOLD = 0.78`, the speaker was perpetually classified as `Uncertain Speaker`.

---

### Defect 4: Unsanctioned Fallback Prompts to Master PIN
- **Files:** `actions/voice_biometrics.py`, `actions/anti_theft.py`, `main.py`
- When `identity_engine` classified a speaker as `Uncertain Speaker`, it returned `requires_challenge = True` with challenge type `PIN`.
- Tool descriptions declared: *"enter your master PIN to silence"* or *"enter master PIN to unlock"*, which instructed the LLM planner to request a PIN whenever biometrics failed.

---

## 2. Remediation Overview

| Defect Area | Prior Vulnerable State | Remediated Production State |
|---|---|---|
| **Master PIN Creation** | Random 6-digit secret PIN generated and lost | Zero-PIN default: unconfigured (`pin_hash=""`). Only authorized physical console recovery can set a known recovery PIN. |
| **Facial Representation** | Pixel SHA-256 / mocked boolean | 128-dimensional AC-DCT normalized spatial frequency representation with zero DC component (lighting invariant). |
| **Face Liveness** | Fixed frame delta check ($>0.04$) without upper bound | Multi-frame dynamic micro-movement bounds ($0.8 \le \Delta \le 40.0$), rejecting both static photos ($\Delta < 0.8$) and scene pans ($\Delta > 40.0$). |
| **Acoustic Profiling** | 20 vs 32-dim dimension mismatch | Unified 32-dimensional spectral-energy acoustic vector across all engines, verified on 16 kHz hardware PCM. |
| **Fallback Gate** | Prompt for Master PIN on biometric failure | Strict Fail-Closed Lockout: "Authentication failed. Owner mode locked." Zero PIN prompts emitted. |

---

## 3. Conclusion

The authentication deadlock was a architectural failure combining uncommunicated randomized credentials with mismatched biometric feature spaces. By implementing real normalized vector embeddings for both face (128-dim DCT) and voice (32-dim acoustic), calibrating liveness thresholds, and enforcing a strict zero-PIN default, the authentication pipeline is now deterministic, secure, and fully aligned with the master engineering policy.
