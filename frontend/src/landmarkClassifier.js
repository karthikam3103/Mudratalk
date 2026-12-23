/**
 * Classical Indian Dance (Bharatanatyam) Mudra Landmark Classifier
 * Classifies mudras using 21 3D hand joints from MediaPipe Hands.
 *
 * Fully scale-invariant: Normalizes distances by each finger's own phalanx
 * length so distance from the camera (near vs far) never alters recognition.
 *
 * Alapadma uses strict aspect-corrected fan-arc & thumb posture checks so a
 * casual flat splayed open hand is rejected as "Unknown Pose".
 */

function dist2d(p1, p2, aspect = 1) {
  const dx = (p1.x - p2.x) * aspect;
  const dy = p1.y - p2.y;
  return Math.sqrt(dx * dx + dy * dy);
}

// Compute angle (in degrees) between three points with vertex at p2
function angleBetween(p1, p2, p3, aspect = 1) {
  const v1 = { x: (p1.x - p2.x) * aspect, y: p1.y - p2.y };
  const v2 = { x: (p3.x - p2.x) * aspect, y: p3.y - p2.y };
  const dot = v1.x * v2.x + v1.y * v2.y;
  const mag1 = Math.sqrt(v1.x * v1.x + v1.y * v1.y);
  const mag2 = Math.sqrt(v2.x * v2.x + v2.y * v2.y);
  if (mag1 === 0 || mag2 === 0) return 0;
  const cos = Math.max(-1, Math.min(1, dot / (mag1 * mag2)));
  return (Math.acos(cos) * 180) / Math.PI;
}

// Compute angle (in degrees) between two free vectors (a1->a2) and (b1->b2)
function vectorAngle(a1, a2, b1, b2, aspect = 1) {
  const v1 = { x: (a2.x - a1.x) * aspect, y: a2.y - a1.y };
  const v2 = { x: (b2.x - b1.x) * aspect, y: b2.y - b1.y };
  const dot = v1.x * v2.x + v1.y * v2.y;
  const mag1 = Math.sqrt(v1.x * v1.x + v1.y * v1.y);
  const mag2 = Math.sqrt(v2.x * v2.x + v2.y * v2.y);
  if (mag1 === 0 || mag2 === 0) return 0;
  const cos = Math.max(-1, Math.min(1, dot / (mag1 * mag2)));
  return (Math.acos(cos) * 180) / Math.PI;
}

export const HAND_CONNECTIONS = [
  // Thumb
  [0, 1], [1, 2], [2, 3], [3, 4],
  // Index
  [0, 5], [5, 6], [6, 7], [7, 8],
  // Middle
  [0, 9], [9, 10], [10, 11], [11, 12],
  // Ring
  [0, 13], [13, 14], [14, 15], [15, 16],
  // Pinky
  [0, 17], [17, 18], [18, 19], [19, 20],
  // Palm base
  [5, 9], [9, 13], [13, 17],
];

export function drawHandSkeleton(ctx, landmarks, width, height, color = "rgba(255, 255, 255, 0.9)") {
  if (!landmarks || landmarks.length < 21) return;

  ctx.save();
  ctx.lineWidth = 3.5;
  ctx.strokeStyle = color;
  ctx.lineCap = "round";
  ctx.shadowColor = "rgba(255, 77, 121, 0.4)";
  ctx.shadowBlur = 6;

  for (const [startIdx, endIdx] of HAND_CONNECTIONS) {
    const p1 = landmarks[startIdx];
    const p2 = landmarks[endIdx];
    ctx.beginPath();
    ctx.moveTo(p1.x * width, p1.y * height);
    ctx.lineTo(p2.x * width, p2.y * height);
    ctx.stroke();
  }

  // Draw knuckles
  for (let i = 0; i < landmarks.length; i++) {
    const pt = landmarks[i];
    const x = pt.x * width;
    const y = pt.y * height;

    ctx.beginPath();
    if ([4, 8, 12, 16, 20].includes(i)) {
      // Fingertip points: larger glowing rose accent
      ctx.arc(x, y, 7, 0, 2 * Math.PI);
      ctx.fillStyle = "#ff4d79";
    } else {
      ctx.arc(x, y, 4.5, 0, 2 * Math.PI);
      ctx.fillStyle = "#ffffff";
    }
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "#1b1115";
    ctx.stroke();
  }
  ctx.restore();
}

/**
 * Classify a Single Hand (Asamyuta Hasta)
 */
export function classifyLandmarks(lm, aspect = 1) {
  if (!lm || lm.length < 21) {
    return { mudra: null, confidence: 0, recognized: false };
  }

  const safeAspect = Number.isFinite(aspect) && aspect > 0.2 && aspect < 5 ? aspect : 1;

  const wrist = lm[0];
  const thumbTip = lm[4];
  const thumbMCP = lm[2];

  const indexTip = lm[8];
  const indexDIP = lm[7];
  const indexPIP = lm[6];
  const indexMCP = lm[5];

  const middleTip = lm[12];
  const middleDIP = lm[11];
  const middlePIP = lm[10];
  const middleMCP = lm[9];

  const ringTip = lm[16];
  const ringDIP = lm[15];
  const ringPIP = lm[14];
  const ringMCP = lm[13];

  const pinkyTip = lm[20];
  const pinkyDIP = lm[19];
  const pinkyPIP = lm[18];
  const pinkyMCP = lm[17];

  const palmScale = Math.max(0.001, dist2d(wrist, middleMCP));

  const analyzeFinger = (tip, dip, pip, mcp) => {
    const phalanx = Math.max(0.0001, dist2d(pip, mcp));
    const tipMcpRatio = dist2d(tip, mcp) / phalanx;
    const tipWrist = dist2d(tip, wrist);
    const pipWrist = Math.max(0.0001, dist2d(pip, wrist));
    const mcpWrist = Math.max(0.0001, dist2d(mcp, wrist));
    const tipWristRatio = tipWrist / pipWrist;
    const pipAngle = angleBetween(tip, pip, mcp);
    const dipAngle = angleBetween(tip, dip, pip);

    const isExtended = tipMcpRatio > 1.24 && tipWristRatio > 0.96;
    const isStraight = isExtended && pipAngle >= 146 && tipWristRatio > 1.00;
    const isBentHook =
      pipAngle >= 85 && pipAngle < 140 && tipWrist > mcpWrist * 0.86;
    const isCurled = tipMcpRatio <= 1.25 || tipWristRatio < 0.95;

    return {
      isExtended,
      isStraight,
      isBentHook,
      isCurled,
      pipAngle,
      dipAngle,
      tipWrist,
      tipWristRatio,
    };
  };

  const index = analyzeFinger(indexTip, indexDIP, indexPIP, indexMCP);
  const middle = analyzeFinger(middleTip, middleDIP, middlePIP, middleMCP);
  const ring = analyzeFinger(ringTip, ringDIP, ringPIP, ringMCP);
  const pinky = analyzeFinger(pinkyTip, pinkyDIP, pinkyPIP, pinkyMCP);

  const thumbAngle = angleBetween(thumbTip, wrist, indexMCP);
  const thumbToIndexMCP = dist2d(thumbTip, indexMCP) / palmScale;
  const thumbToRingMCP = dist2d(thumbTip, ringMCP) / palmScale;
  const thumbExtendedWide = thumbAngle > 28 || thumbToIndexMCP > 0.48;

  const thumbIndexDist = dist2d(thumbTip, indexTip) / palmScale;
  const thumbMiddleDist = dist2d(thumbTip, middleTip) / palmScale;
  const thumbRingDist = dist2d(thumbTip, ringTip) / palmScale;
  const thumbPinkyDist = dist2d(thumbTip, pinkyTip) / palmScale;

  const indexMiddleSpread = dist2d(indexTip, middleTip) / palmScale;
  const middleRingSpread = dist2d(middleTip, ringTip) / palmScale;
  const ringPinkySpread = dist2d(ringTip, pinkyTip) / palmScale;

  // ----------------------------------------------------
  // GESTURE MATCHING RULES FOR ALL 28 ASAMYUTA MUDRAS
  // Priority: specific tip pinches & unmistakable hooks first,
  // clean upright finger combinations second, so common mudras
  // like Pataka and Tripataka are never shadowed.
  // ----------------------------------------------------

  // 1. Mukula: All 5 fingertips meet together at one point
  if (
    thumbIndexDist < 0.40 &&
    thumbMiddleDist < 0.42 &&
    thumbRingDist < 0.44 &&
    thumbPinkyDist < 0.52 &&
    middle.tipWrist > palmScale * 0.70
  ) {
    return {
      mudra: "Mukula",
      confidence: 0.99,
      recognized: true,
      meaning: "Flower bud — all five fingertips brought together at one point.",
    };
  }

  // 2. Hamsasya: Thumb & Index tips touch; Middle, Ring, Pinky extended
  if (
    thumbIndexDist < 0.34 &&
    thumbMiddleDist >= 0.42 &&
    middle.isExtended &&
    ring.isExtended &&
    pinky.isExtended
  ) {
    return {
      mudra: "Hamsasya",
      confidence: 0.98,
      recognized: true,
      meaning: "Swan's beak — thumb and index fingertips joined, other fingers open.",
    };
  }

  // 3. Katakamukha: Thumb meets Index & Middle tips; Ring & Pinky extended
  if (
    thumbIndexDist < 0.44 &&
    thumbMiddleDist < 0.48 &&
    ring.isExtended &&
    pinky.isExtended
  ) {
    return {
      mudra: "Katakamukha",
      confidence: 0.96,
      recognized: true,
      meaning: "Bracelet opening — thumb joins index and middle while ring and little rise.",
    };
  }

  // 4. Bhramara: Thumb & Middle tips join; Index curled inward; Ring & Pinky extended
  if (
    thumbMiddleDist < 0.44 &&
    index.isCurled &&
    ring.isExtended &&
    pinky.isExtended
  ) {
    return {
      mudra: "Bhramara",
      confidence: 0.96,
      recognized: true,
      meaning: "Bee gesture — index curled, middle meets thumb, ring and pinky extended.",
    };
  }

  // 5. Mayura: Thumb & Ring tips touch; Index, Middle, Pinky extended
  if (
    thumbRingDist < 0.36 &&
    index.isExtended &&
    middle.isExtended &&
    pinky.isExtended
  ) {
    return {
      mudra: "Mayura",
      confidence: 0.98,
      recognized: true,
      meaning: "Peacock — ring fingertip touches thumb while other three extend.",
    };
  }

  // 6. Simhamukha: Thumb touches Middle & Ring tips; Index & Pinky extended
  if (
    thumbMiddleDist < 0.48 &&
    thumbRingDist < 0.48 &&
    index.isExtended &&
    pinky.isExtended &&
    !middle.isExtended &&
    !ring.isExtended
  ) {
    return {
      mudra: "Simhamukha",
      confidence: 0.97,
      recognized: true,
      meaning: "Lion's face — middle and ring tips touch thumb, outer fingers extended.",
    };
  }

  // 7. Closed fist & hooked-index single-finger variants: Tamrachuda, Kapittha, Shikhara, Mushti
  if (middle.isCurled && ring.isCurled && pinky.isCurled) {
    // Tamrachuda: Index raised and bent like a rooster crest (distinct from straight Suchi)
    if (index.isBentHook && index.tipWristRatio > 1.05 && !thumbExtendedWide) {
      return {
        mudra: "Tamrachuda",
        confidence: 0.95,
        recognized: true,
        meaning: "Rooster gesture — index finger raised and curved like a crest.",
      };
    }

    if (index.isCurled) {
      const thumbRaised =
        thumbTip.y < thumbMCP.y && dist2d(thumbTip, wrist) > palmScale * 0.85;

      if (thumbRaised && thumbIndexDist < 0.34) {
        return {
          mudra: "Kapittha",
          confidence: 0.96,
          recognized: true,
          meaning: "Wood apple — index finger bent over the tip of the raised thumb.",
        };
      }

      if (thumbRaised) {
        return {
          mudra: "Shikhara",
          confidence: 0.98,
          recognized: true,
          meaning: "Spire / peak — closed fist with thumb raised straight upward.",
        };
      }

      return {
        mudra: "Mushti",
        confidence: 0.97,
        recognized: true,
        meaning: "Fist — all four fingers tightly curled with thumb wrapped across.",
      };
    }
  }

  // 8. Index finger only extended: Chandrakala vs Suchi
  if (index.isExtended && middle.isCurled && ring.isCurled && pinky.isCurled) {
    if (thumbExtendedWide) {
      return {
        mudra: "Chandrakala",
        confidence: 0.98,
        recognized: true,
        meaning: "Crescent moon — index extended upward with thumb stretched wide.",
      };
    }
    return {
      mudra: "Suchi",
      confidence: 0.98,
      recognized: true,
      meaning: "Needle — index finger pointing upward with remaining fingers curled.",
    };
  }

  // 9. Two fingers extended: Kartarimukha (V) vs Ardhapataka (together)
  if (index.isExtended && middle.isExtended && ring.isCurled && pinky.isCurled) {
    if (indexMiddleSpread > 0.30) {
      return {
        mudra: "Kartarimukha",
        confidence: 0.98,
        recognized: true,
        meaning: "Scissors face — index and middle fingers spread apart in a V.",
      };
    }
    return {
      mudra: "Ardhapataka",
      confidence: 0.97,
      recognized: true,
      meaning: "Half-flag — index and middle straight together, ring and pinky curled.",
    };
  }

  // 10. Sandamsha & Padmakosha (hollow lotus-cup: all 3-4 main fingers strongly curved forward)
  const clearlyCuppedPalm =
    index.pipAngle < 142 &&
    middle.pipAngle < 142 &&
    ring.pipAngle < 142 &&
    middle.tipWrist > palmScale * 0.90 &&
    middle.tipWristRatio > 0.92;

  if (
    clearlyCuppedPalm &&
    thumbIndexDist >= 0.40 &&
    thumbIndexDist < 0.74 &&
    thumbMiddleDist < 0.78 &&
    thumbRingDist < 0.86
  ) {
    return {
      mudra: "Sandamsha",
      confidence: 0.94,
      recognized: true,
      meaning: "Pincers — cupped fingertips gently drawn closer toward the thumb.",
    };
  }

  if (
    clearlyCuppedPalm &&
    pinky.pipAngle < 148 &&
    thumbIndexDist >= 0.48 &&
    indexMiddleSpread > 0.22 &&
    middleRingSpread > 0.20
  ) {
    return {
      mudra: "Padmakosha",
      confidence: 0.95,
      recognized: true,
      meaning: "Lotus bud — five separated fingers softly curved inward into a cup.",
    };
  }

  // 11. Shukatunda: Index strongly curved AND Ring bent/curled; Middle & Pinky straight upright
  if (
    index.isBentHook &&
    middle.isStraight &&
    (ring.isCurled || ring.pipAngle < 138) &&
    pinky.isStraight
  ) {
    return {
      mudra: "Shukatunda",
      confidence: 0.95,
      recognized: true,
      meaning: "Parrot's beak — both index and ring fingers bent down from Arala.",
    };
  }

  // 12. Arala: Only Index clearly curved inward like a bow; Middle, Ring, Pinky straight
  if (
    (index.isBentHook || index.isCurled) &&
    middle.isStraight &&
    ring.isStraight &&
    pinky.isStraight
  ) {
    return {
      mudra: "Arala",
      confidence: 0.95,
      recognized: true,
      meaning: "Bent gesture — index finger curved inward while other three stand straight.",
    };
  }

  // 13. Ring finger bent/curled while Index, Middle, Pinky extend: Tripataka vs Kangula
  const ringFoldedDown =
    ring.isCurled ||
    (!ring.isStraight && ring.tipWrist < middle.tipWrist * 0.78);

  if (index.isExtended && middle.isExtended && ringFoldedDown && pinky.isExtended) {
    // Kangula only triggers when thumb spreads distinctly wide & fingers softly cup
    if (thumbAngle > 40 && thumbToIndexMCP > 0.56) {
      return {
        mudra: "Kangula",
        confidence: 0.94,
        recognized: true,
        meaning: "Bell gesture — ring finger curled inward with thumb and outer fingers wide.",
      };
    }
    return {
      mudra: "Tripataka",
      confidence: 0.98,
      recognized: true,
      meaning: "Three-part flag — ring finger bent down while index, middle, pinky stay straight.",
    };
  }

  // 14. Three fingers extended (Pinky curled): Trishula
  if (index.isExtended && middle.isExtended && ring.isExtended && pinky.isCurled) {
    return {
      mudra: "Trishula",
      confidence: 0.96,
      recognized: true,
      meaning: "Trident — index, middle, and ring extended with pinky and thumb folded.",
    };
  }

  // 15. Hamsapaksha: Thumb & Pinky straight while all 3 middle fingers bend clearly forward
  if (
    pinky.isStraight &&
    thumbExtendedWide &&
    index.pipAngle < 140 &&
    middle.pipAngle < 140 &&
    ring.pipAngle < 140
  ) {
    return {
      mudra: "Hamsapaksha",
      confidence: 0.94,
      recognized: true,
      meaning: "Swan's wing — thumb and pinky open with three middle fingers arched forward.",
    };
  }

  // 16. Mrigashirsha: Pinky & Thumb extended wide; three middle fingers curled
  if (
    pinky.isExtended &&
    !middle.isExtended &&
    !ring.isExtended &&
    thumbExtendedWide
  ) {
    return {
      mudra: "Mrigashirsha",
      confidence: 0.97,
      recognized: true,
      meaning: "Deer's head — thumb and pinky extended, three middle fingers bent forward.",
    };
  }

  // 17. All 4 fingers extended: Alapadma (strict!), Ardhachandra, Chatura, Sarpashirsha, Pataka
  if (index.isExtended && middle.isExtended && ring.isExtended && pinky.isExtended) {
    const isSpreadWide =
      indexMiddleSpread > 0.30 ||
      middleRingSpread > 0.30 ||
      ringPinkySpread > 0.30;

    if (isSpreadWide) {
      // STRICT Alapadma check (matches Mudra_20_Alapadma.jpg):
      // Reject casual flat splayed open hands where thumb sticks straight out sideways.
      const isoPalmScale = Math.max(0.001, dist2d(wrist, middleMCP, safeAspect));
      const isoIndexMidSpread = dist2d(indexTip, middleTip, safeAspect) / isoPalmScale;
      const isoMidRingSpread = dist2d(middleTip, ringTip, safeAspect) / isoPalmScale;
      const isoRingPinkySpread = dist2d(ringTip, pinkyTip, safeAspect) / isoPalmScale;
      const isoThumbAngle = angleBetween(thumbTip, wrist, indexMCP, safeAspect);
      const isoThumbToIndexMCP = dist2d(thumbTip, indexMCP, safeAspect) / isoPalmScale;
      const thumbIndexFingerAngle = vectorAngle(thumbMCP, thumbTip, indexMCP, indexTip, safeAspect);
      const indexPinkyFanAngle = vectorAngle(indexMCP, indexTip, pinkyMCP, pinkyTip, safeAspect);

      const allFingersFanned =
        isoIndexMidSpread >= 0.28 &&
        isoMidRingSpread >= 0.26 &&
        isoRingPinkySpread >= 0.24 &&
        indexPinkyFanAngle >= 68;
      const thumbInLotusPosture =
        isoThumbAngle <= 58 &&
        thumbIndexFingerAngle <= 45 &&
        isoThumbToIndexMCP <= 0.90;

      if (allFingersFanned && thumbInLotusPosture) {
        return {
          mudra: "Alapadma",
          confidence: 0.96,
          recognized: true,
          meaning: "Full-bloomed lotus — fingers fanned wide in an arc with thumb raised beside index.",
        };
      }

      // Any other spread/splayed flat open hand is NOT Alapadma -> Unknown Pose
      return {
        mudra: "Unknown Pose",
        confidence: 0.0,
        recognized: false,
        meaning: "Not a recognized mudra from the library. Match your hand closely to a reference pose.",
      };
    }

    if (thumbExtendedWide) {
      return {
        mudra: "Ardhachandra",
        confidence: 0.98,
        recognized: true,
        meaning: "Half-moon — four fingers together with thumb stretched outward.",
      };
    }

    // Chatura: thumb tucked across palm directly toward ring MCP (closer to ring than index)
    if (
      thumbToRingMCP < thumbToIndexMCP * 0.92 &&
      thumbToRingMCP < 0.38 &&
      ringPinkySpread > 0.24
    ) {
      return {
        mudra: "Chatura",
        confidence: 0.94,
        recognized: true,
        meaning: "Clever gesture — thumb tucked at ring base, three middle out, pinky raised.",
      };
    }

    // Sarpashirsha: ALL 3 main fingers cupped noticeably at the distal/PIP joints
    const cobraHoodCupped =
      (index.dipAngle < 142 && middle.dipAngle < 142 && ring.dipAngle < 142) ||
      (index.pipAngle < 144 && middle.pipAngle < 144 && ring.pipAngle < 144);

    if (cobraHoodCupped) {
      return {
        mudra: "Sarpashirsha",
        confidence: 0.95,
        recognized: true,
        meaning: "Snake hood — fingers together with palm hollowed and fingertips curved inward.",
      };
    }

    return {
      mudra: "Pataka",
      confidence: 0.99,
      recognized: true,
      meaning: "Flag — all four fingers straight together with thumb bent inward.",
    };
  }

  return {
    mudra: "Unknown Pose",
    confidence: 0.0,
    recognized: false,
    meaning: "Position your hand into one of the classical mudras.",
  };
}

/**
 * Classify Double Hands (Samyuta Hasta)
 */
export function classifyDoubleHands(leftLm, rightLm) {
  if (!leftLm || !rightLm || leftLm.length < 21 || rightLm.length < 21) {
    return null;
  }

  const leftWrist = leftLm[0];
  const rightWrist = rightLm[0];
  const leftMidTip = leftLm[12];
  const rightMidTip = rightLm[12];

  const wristDist = dist2d(leftWrist, rightWrist);
  const tipDist = dist2d(leftMidTip, rightMidTip);

  const leftClass = classifyLandmarks(leftLm);
  const rightClass = classifyLandmarks(rightLm);

  // 1. Anjali (Namaste / Prayer): Both palms flat (Pataka) touching palms & fingertips
  const leftIsFlat = leftClass.mudra === "Pataka" || leftClass.mudra === "Ardhachandra";
  const rightIsFlat = rightClass.mudra === "Pataka" || rightClass.mudra === "Ardhachandra";

  if (leftIsFlat && rightIsFlat && tipDist < 0.20) {
    return {
      mudra: "Anjali",
      confidence: 0.99,
      recognized: true,
      meaning: "Salutation — prayer, greeting, showing reverence to the deity or teacher.",
    };
  }

  // 2. Shivalinga: One hand in Shikhara (fist with thumb up) resting on top of flat palm
  const leftIsShik = leftClass.mudra === "Shikhara";
  const rightIsShik = rightClass.mudra === "Shikhara";

  if ((leftIsShik && rightIsFlat) || (rightIsShik && leftIsFlat)) {
    return {
      mudra: "Shivalinga",
      confidence: 0.98,
      recognized: true,
      meaning: "Lord Shiva — divine representation of Lord Shiva.",
    };
  }

  // 3. Svastika: Both hands in Pataka crossed at wrists
  if (leftClass.mudra === "Pataka" && rightClass.mudra === "Pataka" && wristDist < 0.18) {
    return {
      mudra: "Svastika",
      confidence: 0.97,
      recognized: true,
      meaning: "Auspicious cross — clouds, sky, or praise.",
    };
  }

  // Fallback: Combine single hand results
  if (leftClass.recognized && rightClass.recognized) {
    return {
      mudra: `${leftClass.mudra} + ${rightClass.mudra}`,
      confidence: Math.min(leftClass.confidence, rightClass.confidence),
      recognized: true,
      meaning: `Left: ${leftClass.meaning} | Right: ${rightClass.meaning}`,
    };
  }

  return leftClass.recognized ? leftClass : rightClass;
}
