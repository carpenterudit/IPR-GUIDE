import { useId } from "react";

interface WorkspaceBackgroundProps {
  paused?: boolean;
}

export function WorkspaceBackground({ paused = false }: WorkspaceBackgroundProps) {
  const uid = useId().replace(/:/g, "");
  const ids = {
    bulbAura: `ipr-bulb-aura-${uid}`,
    deskGlow: `ipr-desk-glow-${uid}`,
    deskWood: `ipr-desk-wood-${uid}`,
    screenBg: `ipr-screen-bg-${uid}`,
    screenClip: `ipr-screen-clip-${uid}`,
    notebookGlow: `ipr-notebook-glow-${uid}`,
    vignetteRight: `ipr-vignette-right-${uid}`,
    vignetteTop: `ipr-vignette-top-${uid}`,
  };

  return (
    <div
      aria-hidden="true"
      data-testid="workspace-background"
      data-paused={paused ? "true" : "false"}
      className="pointer-events-none fixed inset-0 z-0 hidden select-none overflow-hidden md:block"
    >
      {/* Subtle architectural dark grid texture blended across studio */}
      <div
        className="absolute inset-0 opacity-[0.06]"
        style={{
          backgroundImage:
            "linear-gradient(to right, rgba(255,255,255,0.16) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.16) 1px, transparent 1px)",
          backgroundSize: "56px 56px",
          maskImage: "radial-gradient(circle at 30% 62%, black 12%, transparent 72%)",
          WebkitMaskImage: "radial-gradient(circle at 30% 62%, black 12%, transparent 72%)",
        }}
      />

      {/* Layered Lower-Left Research Workspace Composition */}
      <svg
        viewBox="0 0 1100 680"
        preserveAspectRatio="xMinYMax slice"
        className="absolute bottom-0 left-0 h-[66vh] max-h-[600px] w-full max-w-[1080px] opacity-85 lg:w-[68%]"
      >
        <defs>
          <radialGradient id={ids.bulbAura} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#F5C27A" stopOpacity="0.46" />
            <stop offset="32%" stopColor="#C5A572" stopOpacity="0.22" />
            <stop offset="68%" stopColor="#C5A572" stopOpacity="0.06" />
            <stop offset="100%" stopColor="#080808" stopOpacity="0" />
          </radialGradient>

          <radialGradient id={ids.deskGlow} cx="50%" cy="40%" r="55%">
            <stop offset="0%" stopColor="#C5A572" stopOpacity="0.24" />
            <stop offset="55%" stopColor="#8C6D46" stopOpacity="0.08" />
            <stop offset="100%" stopColor="#080808" stopOpacity="0" />
          </radialGradient>

          <linearGradient id={ids.deskWood} x1="0%" y1="0%" x2="100%" y2="15%">
            <stop offset="0%" stopColor="#14110E" />
            <stop offset="48%" stopColor="#1A1612" />
            <stop offset="100%" stopColor="#0C0B0A" />
          </linearGradient>

          <linearGradient id={ids.screenBg} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#101215" />
            <stop offset="100%" stopColor="#090A0C" />
          </linearGradient>

          <linearGradient id={ids.notebookGlow} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#F5C27A" stopOpacity="0.22" />
            <stop offset="50%" stopColor="#F5F5F5" stopOpacity="0.08" />
            <stop offset="100%" stopColor="#080808" stopOpacity="0" />
          </linearGradient>

          <linearGradient id={ids.vignetteRight} x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#080808" stopOpacity="0" />
            <stop offset="72%" stopColor="#080808" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#080808" stopOpacity="1" />
          </linearGradient>

          <linearGradient id={ids.vignetteTop} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#080808" stopOpacity="0.96" />
            <stop offset="30%" stopColor="#080808" stopOpacity="0.25" />
            <stop offset="100%" stopColor="#080808" stopOpacity="0" />
          </linearGradient>

          <clipPath id={ids.screenClip}>
            <polygon points="315,310 618,325 606,544 303,522" />
          </clipPath>
        </defs>

        {/* Ambient Warm Desk Aura from Edison Bulb */}
        <ellipse
          cx="235"
          cy="405"
          rx="290"
          ry="230"
          fill={`url(#${ids.bulbAura})`}
          className="ipr-studio-bulb-anim"
        />

        {/* Dark Wooden Desk Plane */}
        <polygon points="0,565 1040,585 1040,680 0,680" fill={`url(#${ids.deskWood})`} />
        <line
          x1="0"
          y1="565"
          x2="960"
          y2="584"
          stroke="#C5A572"
          strokeOpacity="0.14"
          strokeWidth="1.2"
        />
        <ellipse
          cx="290"
          cy="600"
          rx="320"
          ry="65"
          fill={`url(#${ids.deskGlow})`}
          className="ipr-studio-desk-anim"
        />

        {/* Small Indoor Potted Plant (Back Left of Desk) */}
        <g transform="translate(24, 385)">
          {/* Ceramic Pot */}
          <path
            d="M28,150 L74,150 L68,186 L34,186 Z"
            fill="#151517"
            stroke="#2D2D31"
            strokeWidth="1.2"
          />
          <ellipse cx="51" cy="150" rx="23" ry="5" fill="#1E1E22" />
          {/* Gentle Swaying Botanical Leaves */}
          <g className="ipr-studio-leaf-anim">
            <path
              d="M50,148 C48,118 32,96 14,82 C26,108 38,128 48,148 Z"
              fill="#1E251F"
              stroke="#324034"
              strokeOpacity="0.55"
              strokeWidth="1"
            />
            <path
              d="M52,148 C54,110 44,78 48,48 C58,76 62,112 54,148 Z"
              fill="#232B24"
              stroke="#3D4C3E"
              strokeOpacity="0.55"
              strokeWidth="1"
            />
            <path
              d="M53,148 C64,116 80,96 96,80 C84,108 70,128 55,148 Z"
              fill="#1B211C"
              stroke="#313D32"
              strokeOpacity="0.5"
              strokeWidth="1"
            />
            <path
              d="M51,148 C40,126 22,118 8,120 C24,132 38,138 49,148 Z"
              fill="#171D18"
            />
          </g>
        </g>

        {/* Edison Bulb Lamp Seated Behind Book Stack */}
        <g transform="translate(154, 304)">
          {/* Glass Bulb Envelope */}
          <path
            d="M46,18 C22,18 6,36 6,60 C6,78 18,92 27,108 C30,114 31,120 31,124 L61,124 C61,120 62,114 65,108 C74,92 86,78 86,60 C86,36 70,18 46,18 Z"
            fill="#1A1510"
            fillOpacity="0.72"
            stroke="#C5A572"
            strokeOpacity="0.4"
            strokeWidth="1.4"
          />
          {/* Inner Warm Glass Specular Highlight */}
          <path
            d="M22,42 C18,52 18,65 24,78"
            fill="none"
            stroke="#F5C27A"
            strokeOpacity="0.32"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
          {/* Coiled Warm Filament */}
          <g className="ipr-studio-bulb-anim">
            <circle cx="46" cy="64" r="34" fill={`url(#${ids.bulbAura})`} />
            <path
              d="M36,118 L39,74 M56,118 L53,74"
              stroke="#C5A572"
              strokeOpacity="0.7"
              strokeWidth="1.2"
            />
            <path
              d="M36,74 C36,52 41,48 46,66 C51,48 56,52 56,74"
              fill="none"
              stroke="#F5C27A"
              strokeWidth="2.1"
              strokeLinecap="round"
            />
            <path
              d="M39,65 L53,65"
              stroke="#FFE3B3"
              strokeOpacity="0.9"
              strokeWidth="1.2"
            />
          </g>
          {/* Brass Socket Base */}
          <rect
            x="30"
            y="123"
            width="32"
            height="18"
            rx="3"
            fill="#28221B"
            stroke="#C5A572"
            strokeOpacity="0.38"
            strokeWidth="1"
          />
          <line x1="31" y1="129" x2="61" y2="129" stroke="#C5A572" strokeOpacity="0.28" />
          <line x1="31" y1="135" x2="61" y2="135" stroke="#C5A572" strokeOpacity="0.28" />
        </g>

        {/* Stack of 4 Hardcover Intellectual Property Books */}
        <g transform="translate(36, 456)">
          {/* Book 1 (Top): PATENTS */}
          <g transform="translate(24, 0)">
            <rect
              x="0"
              y="0"
              width="256"
              height="30"
              rx="4"
              fill="#191614"
              stroke="#C5A572"
              strokeOpacity="0.24"
              strokeWidth="1"
            />
            <line x1="16" y1="2" x2="242" y2="2" stroke="#F5C27A" strokeOpacity="0.28" strokeWidth="1" />
            <text
              x="128"
              y="19"
              textAnchor="middle"
              fill="#A68D67"
              fillOpacity="0.72"
              fontSize="10.5"
              letterSpacing="4"
              fontFamily="Inter, sans-serif"
              fontWeight="500"
            >
              PATENTS
            </text>
          </g>

          {/* Book 2: TRADEMARKS */}
          <g transform="translate(10, 31)">
            <rect
              x="0"
              y="0"
              width="278"
              height="32"
              rx="4"
              fill="#141416"
              stroke="rgba(255,255,255,0.1)"
              strokeWidth="1"
            />
            <line x1="14" y1="1" x2="262" y2="1" stroke="#C5A572" strokeOpacity="0.16" />
            <text
              x="139"
              y="20"
              textAnchor="middle"
              fill="#8B8B92"
              fillOpacity="0.7"
              fontSize="10"
              letterSpacing="3.8"
              fontFamily="Inter, sans-serif"
              fontWeight="500"
            >
              TRADEMARKS
            </text>
          </g>

          {/* Book 3: INTELLECTUAL PROPERTY */}
          <g transform="translate(0, 64)">
            <rect
              x="0"
              y="0"
              width="304"
              height="38"
              rx="4"
              fill="#171412"
              stroke="#C5A572"
              strokeOpacity="0.18"
              strokeWidth="1"
            />
            <rect x="26" y="6" width="2" height="26" fill="#C5A572" fillOpacity="0.24" />
            <rect x="276" y="6" width="2" height="26" fill="#C5A572" fillOpacity="0.24" />
            <text
              x="152"
              y="23"
              textAnchor="middle"
              fill="#9C8464"
              fillOpacity="0.72"
              fontSize="10"
              letterSpacing="3.2"
              fontFamily="Inter, sans-serif"
              fontWeight="500"
            >
              INTELLECTUAL PROPERTY
            </text>
          </g>

          {/* Book 4 (Base): COPYRIGHT */}
          <g transform="translate(14, 103)">
            <rect
              x="0"
              y="0"
              width="284"
              height="28"
              rx="3"
              fill="#101012"
              stroke="rgba(255,255,255,0.08)"
              strokeWidth="1"
            />
            <text
              x="142"
              y="18"
              textAnchor="middle"
              fill="#73737A"
              fillOpacity="0.65"
              fontSize="9.5"
              letterSpacing="3.8"
              fontFamily="Inter, sans-serif"
              fontWeight="500"
            >
              COPYRIGHT
            </text>
          </g>
        </g>

        {/* Modern Dark Laptop + Clipped Animated Blueprint Screen */}
        <g>
          {/* Outer Lid Frame */}
          <polygon
            points="304,300 630,316 616,554 291,531"
            fill="#131416"
            stroke="rgba(255,255,255,0.12)"
            strokeWidth="1.2"
          />
          {/* Inner Display Bezel */}
          <polygon points="315,310 618,325 606,544 303,522" fill={`url(#${ids.screenBg})`} />

          {/* Strictly Clipped Laptop Screen Animations */}
          <g clipPath={`url(#${ids.screenClip})`}>
            {/* Subtle Technical Blueprint Grid + Concentric Patent Target */}
            <g className="ipr-studio-blueprint-anim" opacity="0.42">
              <g stroke="rgba(255,255,255,0.12)" strokeWidth="0.7">
                <line x1="295" y1="360" x2="635" y2="376" />
                <line x1="295" y1="415" x2="635" y2="431" />
                <line x1="295" y1="470" x2="635" y2="486" />
                <line x1="365" y1="305" x2="352" y2="555" />
                <line x1="445" y1="308" x2="432" y2="555" />
                <line x1="525" y1="312" x2="512" y2="555" />
              </g>
              {/* Target / Patent Schematic Rings */}
              <circle
                cx="408"
                cy="416"
                r="58"
                fill="none"
                stroke="#A3A3A3"
                strokeOpacity="0.28"
                strokeWidth="1.2"
                strokeDasharray="4 4"
              />
              <circle
                cx="408"
                cy="416"
                r="38"
                fill="none"
                stroke="#C5A572"
                strokeOpacity="0.35"
                strokeWidth="1.1"
              />
              <circle
                cx="408"
                cy="416"
                r="17"
                fill="none"
                stroke="#F5F5F5"
                strokeOpacity="0.3"
                strokeWidth="1"
              />
              <line
                x1="340"
                y1="416"
                x2="476"
                y2="416"
                stroke="rgba(255,255,255,0.16)"
                strokeWidth="0.9"
              />
              <line
                x1="408"
                y1="350"
                x2="408"
                y2="484"
                stroke="rgba(255,255,255,0.16)"
                strokeWidth="0.9"
              />
            </g>

            {/* Analytical Bars + Waveform Readout on Right Half of Laptop Display */}
            <g className="ipr-studio-wave-anim">
              <rect x="492" y="346" width="84" height="5" rx="2.5" fill="#F5F5F5" fillOpacity="0.24" />
              <rect x="492" y="360" width="60" height="4" rx="2" fill="#A3A3A3" fillOpacity="0.22" />
              <rect x="492" y="372" width="96" height="4" rx="2" fill="#C5A572" fillOpacity="0.32" />
              <rect x="492" y="384" width="70" height="4" rx="2" fill="#A3A3A3" fillOpacity="0.18" />

              {/* Analytical Waveform Card */}
              <rect
                x="490"
                y="404"
                width="102"
                height="48"
                rx="6"
                fill="rgba(255,255,255,0.03)"
                stroke="rgba(255,255,255,0.1)"
                strokeWidth="0.9"
              />
              <path
                d="M498,434 Q514,414 530,432 T562,424 T586,431"
                fill="none"
                stroke="#C5A572"
                strokeOpacity="0.65"
                strokeWidth="1.6"
                strokeLinecap="round"
              />
            </g>
          </g>

          {/* Laptop Keyboard Base Deck */}
          <polygon
            points="291,531 616,554 676,580 278,560"
            fill="#17181B"
            stroke="rgba(255,255,255,0.1)"
            strokeWidth="1"
          />
          <polygon points="328,539 586,556 606,568 318,554" fill="#0E0F12" />
        </g>

        {/* Foreground Open Research Notebook + Grounded Pen */}
        <g transform="translate(362, 576)">
          {/* Soft Shadow Beneath Notebook */}
          <ellipse cx="110" cy="48" rx="126" ry="18" fill="#000000" fillOpacity="0.55" />

          {/* Dark Cover Base */}
          <polygon points="0,34 106,12 222,28 118,56" fill="#1E1E21" />

          {/* Left Open Page */}
          <polygon
            points="6,31 106,10 112,44 12,50"
            fill="#C7C7C9"
            stroke="#8A8A8E"
            strokeWidth="0.8"
          />
          {/* Right Open Page */}
          <polygon
            points="106,10 214,26 120,52 112,44"
            fill="#D4D4D6"
            stroke="#8A8A8E"
            strokeWidth="0.8"
          />

          {/* Faint Handwritten/Ruled Note Lines */}
          <g stroke="#52525B" strokeOpacity="0.28" strokeWidth="0.8">
            <line x1="28" y1="30" x2="90" y2="18" />
            <line x1="32" y1="36" x2="94" y2="24" />
            <line x1="36" y1="42" x2="88" y2="31" />
            <line x1="126" y1="20" x2="186" y2="29" />
            <line x1="124" y1="26" x2="178" y2="35" />
          </g>

          {/* Subtle Animated Warm Light Sweep Across Pages */}
          <polygon
            points="6,31 106,10 214,26 120,52"
            fill={`url(#${ids.notebookGlow})`}
            className="ipr-studio-notebook-anim"
          />

          {/* Center Spine Fold Shadow */}
          <line x1="106" y1="10" x2="114" y2="47" stroke="#3F3F46" strokeOpacity="0.65" strokeWidth="1.6" />

          {/* Grounded Stylus / Fountain Pen Resting on Desk Beside Notebook */}
          <g transform="translate(182, 16) rotate(22)">
            <ellipse cx="42" cy="8" rx="44" ry="4" fill="#000000" fillOpacity="0.45" />
            <rect
              x="0"
              y="2"
              width="78"
              height="6.5"
              rx="3.2"
              fill="#222226"
              stroke="#52525B"
              strokeWidth="0.7"
            />
            <polygon points="78,2 89,5.25 78,8.5" fill="#9CA3AF" />
            <rect x="18" y="2" width="3" height="6.5" fill="#C5A572" fillOpacity="0.7" />
          </g>
        </g>

        {/* Smooth Edge Vignette Masks Blending Into #080808 */}
        <rect x="0" y="0" width="1100" height="680" fill={`url(#${ids.vignetteRight})`} />
        <rect x="0" y="0" width="1100" height="320" fill={`url(#${ids.vignetteTop})`} />
      </svg>
    </div>
  );
}
