import {Composition} from 'remotion';
import {WeekForecast, sample, type Props} from './WeekForecast';

// One composition per template. Length comes from the props (the voice decides it), never a fixed number.
export const Root = () => (
  <Composition
    id="WeekForecast"
    component={WeekForecast}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={Math.round(sample.duration * 30)}
    defaultProps={sample}
    calculateMetadata={({props}: {props: Props}) => ({durationInFrames: Math.round(props.duration * 30)})}
  />
);
