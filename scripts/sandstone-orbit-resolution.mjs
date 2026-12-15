/** Review controller. A settled view and research mode use the full-resolution buffer. */
export function createOrbitResolution() {
  const scale=[1,.82,.67,.5];
  let index=0, slow=0, fast=0, active=false;
  return {
    orbit(activeOrbit) {
      if (activeOrbit!==active) {
        index=0;
        slow=0;
        fast=0;
      }
      active=activeOrbit;
      return scale[index];
    },
    samples(samples) {
      if (!active) return 1;
      for(const time of samples) {
        slow=time>30?slow+1:0;
        fast=time<15?fast+1:0;
        if(slow>=5&&index<scale.length-1) {
          index++;
          slow=fast=0;
          break; // Apply the new scale before learning from another frame.
        }
        if(fast>=10&&index>0) {
          index--;
          slow=fast=0;
          break;
        }
      }
      return scale[index];
    },
  };
}
