import React from 'react';
import {Composition} from 'remotion';
import {SightAnchor} from './SightAnchor';
import {WeekForecast, sample as week} from './WeekForecast';
import {RoundResult, sample as round} from './RoundResult';
import {GuideExplainer, sample as guide} from './GuideExplainer';
import {RelatableMoment, sample as relatable} from './RelatableMoment';
import {HeroSixty, sample as hero} from './HeroSixty';
import {ClockSixty, clockSample} from './ClockSixty';
import {LetterNine, letterSample} from './LetterNine';
import {RefreshTwelve, refreshSample} from './RefreshTwelve';
import {ElenaOne, elenaSample} from './ElenaOne';
import {DoorsSix, doorsSample} from './DoorsSix';
import {CountdownNine, countdownSample} from './CountdownNine';
import {Blueprint, blueprintSample} from './Blueprint';

// One composition per template. Length comes from the props (the voice decides it), never a fixed number.
const length = ({props}: {props: {duration: number}}) => ({durationInFrames: Math.round(props.duration * 30)});
const common = {width: 1080, height: 1920, fps: 30, calculateMetadata: length} as const;

export const Root = () => (
  <>
    <Composition id="WeekForecast" component={WeekForecast} durationInFrames={Math.round(week.duration * 30)} defaultProps={week} {...common} />
    <Composition id="RoundResult" component={RoundResult} durationInFrames={Math.round(round.duration * 30)} defaultProps={round} {...common} />
    <Composition id="GuideExplainer" component={GuideExplainer} durationInFrames={Math.round(guide.duration * 30)} defaultProps={guide} {...common} />
    <Composition id="RelatableMoment" component={RelatableMoment} durationInFrames={Math.round(relatable.duration * 30)} defaultProps={relatable} {...common} />
    <Composition id="Blueprint" component={Blueprint} durationInFrames={Math.round(blueprintSample.duration * 30)} defaultProps={blueprintSample} {...common} />
    <Composition id="CountdownNine" component={CountdownNine} durationInFrames={Math.round(countdownSample.duration * 30)} defaultProps={countdownSample} {...common} />
    <Composition id="DoorsSix" component={DoorsSix} durationInFrames={Math.round(doorsSample.duration * 30)} defaultProps={doorsSample} {...common} />
    <Composition id="ElenaOne" component={ElenaOne} durationInFrames={Math.round(elenaSample.duration * 30)} defaultProps={elenaSample} {...common} />
    <Composition id="RefreshTwelve" component={RefreshTwelve} durationInFrames={Math.round(refreshSample.duration * 30)} defaultProps={refreshSample} {...common} />
    <Composition id="LetterNine" component={LetterNine} durationInFrames={Math.round(letterSample.duration * 30)} defaultProps={letterSample} {...common} />
    <Composition id="ClockSixty" component={ClockSixty} durationInFrames={Math.round(clockSample.duration * 30)} defaultProps={clockSample} {...common} />
    <Composition id="SightAnchor" component={SightAnchor} durationInFrames={120} width={1080} height={1920} fps={30} />
    <Composition id="HeroSixty" component={HeroSixty} durationInFrames={Math.round(hero.duration * 30)} defaultProps={hero} {...common} />
  </>
);
