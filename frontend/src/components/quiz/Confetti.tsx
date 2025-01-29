import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';

export interface ConfettiPiece {
  id: number;
  x: number;
  y: number;
  rotation: number;
  scale: number;
  color: string;
  angle: number;
  velocity: number;
  shape: 'circle' | 'square' | 'triangle' | 'star';
  initialVelocityY: number;
}

export interface ConfettiProps {
  className?: string;                // Optional CSS class for the container
  sourceX?: number;                  // X coordinate where confetti originates (e.g., click position)
  sourceY?: number;                  // Y coordinate where confetti originates (e.g., click position)
  
  // Animation timing controls (all in seconds)
  totalDuration?: number;            // How long the entire animation lasts
  fadeStartTime?: number;            // When to begin fading out (seconds from start)
  fadeDuration?: number;             // How long the fade out takes
  
  // Physics configuration
  gravity?: number;                  // How fast pieces fall (pixels/second²). Higher = faster fall
  initialVelocity?: number;          // Launch speed (pixels/second). Higher = pieces travel further
  spread?: number;                   // Angle range for the explosion (in degrees). Higher = wider spread
  
  // Visual configuration
  pieceCount?: number;               // Total number of confetti pieces to create
  waveDistribution?: {               // How to distribute pieces across three waves
    inner: number;                   // Percentage for inner wave (closest to center)
    middle: number;                  // Percentage for middle wave
    outer: number;                   // Percentage for outer wave (furthest from center)
  };
  pieceSize?: number;                // Size of each confetti piece in pixels
  maxRotation?: number;              // Maximum rotation in degrees (how many times pieces spin)
  rotationSpeed?: number;            // How fast pieces rotate. Higher = faster spinning
}

const colors = [
  '#FCD34D', // yellow
  '#34D399', // green
  '#60A5FA', // blue
  '#F87171', // red
  '#A78BFA', // purple
  '#FBBF24', // orange
  '#EC4899', // pink
  '#6EE7B7', // teal
] as const;

const defaultConfig = {
  // Animation timing
  totalDuration: 30,                  // Animation lasts 8 seconds total
  fadeStartTime: 20,                  // Start fading at 6 seconds
  fadeDuration: 5,                   // Take 2 seconds to fade out
  
  // Physics settings
  gravity: 600,                      // Gravity strength (pixels/second²)
  initialVelocity: 800,             // Initial launch speed (pixels/second)
  spread: 120,                       // 120° spread angle (60° each side from center)
  
  // Piece configuration
  pieceCount: 90,                    // Create 90 total confetti pieces
  waveDistribution: {
    inner: 0.25,                     // 25% of pieces in inner wave (slower)
    middle: 0.35,                    // 35% of pieces in middle wave (medium speed)
    outer: 0.4,                      // 40% of pieces in outer wave (fastest)
  },
  pieceSize: 15,                     // Each piece is 15x15 pixels
  maxRotation: 720,                  // Pieces can rotate up to 720° (2 full spins)
  rotationSpeed: 1,                  // Base rotation speed multiplier
};

export function Confetti({ 
  className = '', 
  sourceX, 
  sourceY,
  totalDuration = defaultConfig.totalDuration,
  fadeStartTime = defaultConfig.fadeStartTime,
  fadeDuration = defaultConfig.fadeDuration,
  gravity = defaultConfig.gravity,
  initialVelocity = defaultConfig.initialVelocity,
  spread = defaultConfig.spread,
  pieceCount = defaultConfig.pieceCount,
  waveDistribution = defaultConfig.waveDistribution,
  pieceSize = defaultConfig.pieceSize,
  maxRotation = defaultConfig.maxRotation,
  rotationSpeed = defaultConfig.rotationSpeed,
}: ConfettiProps): JSX.Element {
  const [pieces, setPieces] = useState<ConfettiPiece[]>([]);

  useEffect(() => {
    const startX = sourceX ?? window.innerWidth / 2;
    const startY = sourceY ?? window.innerHeight / 2;
    const spreadRadians = (spread * Math.PI) / 180;
    let idCounter = 0;

    const createConfettiWave = (count: number, velocityMultiplier: number = 1) => {
      return Array.from({ length: Math.floor(count) }, (_, i) => {
        // Calculate a random angle within the spread range
        // Center the spread around the upward direction (-90 degrees or -Math.PI/2)
        const centerAngle = -Math.PI/2;
        const randomSpread = (Math.random() * spreadRadians) - (spreadRadians/2);
        const angle = centerAngle + randomSpread;
        
        // Add some chaos to the velocities
        const velocityVariance = Math.random() * 0.5 + 0.75; // 75% to 125% of base velocity
        const speed = (initialVelocity * velocityVariance + Math.random() * 600) * velocityMultiplier;
        const initialVelocityY = Math.sin(angle) * speed;
        const horizontalVelocity = Math.cos(angle) * speed;
        
        // More random shapes with varying probabilities
        const shapes: ('circle' | 'square' | 'triangle' | 'star')[] = ['circle', 'square', 'triangle', 'star'];
        const shape = shapes[Math.floor(Math.random() * shapes.length)];

        // More random sizes with a bias towards medium sizes
        const baseScale = 0.5 + Math.pow(Math.random(), 1.5) * 1.5; // Bias towards medium sizes
        const randomRotation = Math.random() * 360;

        return {
          id: Date.now() + idCounter++,
          x: startX,
          y: startY,
          rotation: randomRotation,
          scale: baseScale,
          color: colors[Math.floor(Math.random() * colors.length)],
          angle,
          velocity: horizontalVelocity,
          initialVelocityY,
          shape
        };
      });
    };

    // Calculate piece counts for each wave based on distribution
    const innerCount = Math.floor(pieceCount * waveDistribution.inner);
    const middleCount = Math.floor(pieceCount * waveDistribution.middle);
    const outerCount = pieceCount - innerCount - middleCount;

    const allPieces = [
      ...createConfettiWave(innerCount, 0.8),
      ...createConfettiWave(middleCount, 1),
      ...createConfettiWave(outerCount, 1.2),
    ];

    setPieces(allPieces);

    return () => setPieces([]);
  }, [sourceX, sourceY, initialVelocity, spread, pieceCount, waveDistribution]);

  return (
    <div className={`fixed inset-0 pointer-events-none ${className}`} style={{ zIndex: 9999 }}>
      {pieces.map((piece) => {
        // Calculate more frames for longer durations to ensure smooth animation
        const frameCount = Math.max(120, Math.floor(totalDuration * 60)); // 60fps

        const keyframes = {
          x: Array.from({ length: frameCount }, (_, i) => {
            const t = (i / (frameCount - 1)) * totalDuration;
            return piece.velocity * t;
          }),
          y: Array.from({ length: frameCount }, (_, i) => {
            const t = (i / (frameCount - 1)) * totalDuration;
            return piece.initialVelocityY * t + (gravity * t * t) / 2;
          }),
          rotate: Array.from({ length: frameCount }, (_, i) => {
            const t = i / (frameCount - 1);
            return piece.rotation + (maxRotation * t * rotationSpeed * (Math.random() > 0.5 ? 1 : -1));
          })
        };

        const shapeClass = piece.shape === 'circle' 
          ? 'rounded-full' 
          : piece.shape === 'triangle'
            ? 'clip-path-triangle'
            : piece.shape === 'star'
              ? 'clip-path-star'
              : '';

        return (
          <motion.div
            key={piece.id}
            className={`absolute ${shapeClass}`}
            initial={{
              opacity: 1,
              scale: 0,
              x: 0,
              y: 0,
            }}
            animate={{
              opacity: 1,
              scale: piece.scale,
              x: keyframes.x,
              y: keyframes.y,
              rotate: keyframes.rotate,
            }}
            transition={{
              duration: totalDuration,
              ease: "linear",
              opacity: {
                duration: totalDuration,
                // Keep opacity at 1 throughout the animation
                times: [0, 1],
                values: [1, 1],
                ease: "linear"
              },
              scale: {
                duration: 0.3,
                ease: "easeOut"
              },
              x: { duration: totalDuration, ease: "linear" },
              y: { duration: totalDuration, ease: "linear" },
              rotate: { duration: totalDuration, ease: "linear" }
            }}
            style={{
              position: 'absolute',
              left: piece.x,
              top: piece.y,
              width: pieceSize * piece.scale,
              height: pieceSize * piece.scale,
              backgroundColor: piece.color,
              clipPath: piece.shape === 'triangle' 
                ? 'polygon(50% 0%, 0% 100%, 100% 100%)'
                : piece.shape === 'star'
                  ? 'polygon(50% 0%, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%)'
                  : undefined,
              boxShadow: '0 0 12px rgba(0, 0, 0, 0.15)',
              // Add a trail effect
              mixBlendMode: 'multiply',
              opacity: 0.8,
            }}
          />
        );
      })}
    </div>
  );
} 