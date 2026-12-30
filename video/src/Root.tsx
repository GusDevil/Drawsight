import React from 'react';
import {Composition} from 'remotion';
import {WeekForecast, sample as week} from './WeekForecast';
import {RoundResult, sample as round} from './RoundResult';
import {GuideExplainer, sample as guide} from './GuideExplainer';
import {RelatableMoment, sample as relatable} from './RelatableMoment';
import {HeroSixty, sample as hero} from './HeroSixty';

// One composition per template. Length comes from the props (the voice decides it), never a fixed number.
const length = ({props}: {props: {duration: number}}) => ({durationInFrames: Math.round(props.duration * 30)});
const common = {width: 1080, height: 1920, fps: 30, calculateMetadata: length} as const;

export const Root = () => (
  <>
    <Composition id="WeekForecast" component={WeekForecast} durationInFrames={Math.round(week.duration * 30)} defaultProps={week} {...common} />
    <Composition id="RoundResult" component={RoundResult} durationInFrames={Math.round(round.duration * 30)} defaultProps={round} {...common} />
    <Composition id="GuideExplainer" component={GuideExplainer} durationInFrames={Math.round(guide.duration * 30)} defaultProps={guide} {...common} />
    <Composition id="RelatableMoment" component={RelatableMoment} durationInFrames={Math.round(relatable.duration * 30)} defaultProps={relatable} {...common} />
    <Composition id="HeroSixty" component={HeroSixty} durationInFrames={Math.round(hero.duration * 30)} defaultProps={hero} {...common} />
  </>
);
