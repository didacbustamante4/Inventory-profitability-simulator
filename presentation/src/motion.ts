import gsap from 'gsap'
import { MotionPathPlugin } from 'gsap/MotionPathPlugin'

gsap.registerPlugin(MotionPathPlugin)
gsap.ticker.lagSmoothing(0)
export {gsap}
export const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
