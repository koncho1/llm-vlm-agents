# Heat index

## Overview

The heat index (HI) is a measure of temperature as perceived by humans, combining actual air temperature and relative humidity, in shaded areas; it takes into account that elevated humidity makes hot ambient temperature feel higher than the same temperature with lower humidity, as evaporative cooling of sweat is less effective. For example, when the temperature is 32 °C (90 °F) but relative humidity is high at 70% it feels as hot as 41 °C (106 °F) (the heat index) at low humidity (see § Table of values). The heat index relates to sensed temperatures in the shade without taking into account heating by direct sunlight and physical activity, or cooling by wind.

The human body normally cools itself largely by evaporation of sweat. High relative humidity reduces evaporation and cooling, increasing discomfort and potential heat stress. Different individuals perceive heat differently on the basis of body shape, metabolism, level of hydration, pregnancy, other physical conditions, acclimatisation, and even psychological factors. Measurement of perceived temperature has been based on reports of how hot subjects feel under controlled conditions of temperature and humidity. Besides the heat index, other measures of apparent temperature include the Canadian humidex, the wet-bulb globe temperature, the "relative outdoor temperature", and the proprietary "RealFeel". A term sometimes translated as "heat index" but not accounting for humidity is the national thermal indicator—indicateur thermique national (ITN)−of France, an average of temperature readings at 30 mainland weather stations used to track temperature trends and define heatwaves.

## History

The heat index theoretical structure and supporting equations were developed in 1979 by Robert G. Steadman. Like the wind chill index, the heat index contains assumptions about the human body mass and height, clothing, amount of physical activity, individual heat tolerance, sunlight and ultraviolet radiation exposure, and the wind speed. Significant deviations from these will result in heat index values which do not accurately reflect the perceived temperature.

In Canada, the similar humidex (a Canadian innovation introduced in 1965) is used in place of the heat index. While both the humidex and the heat index are calculated using dew point, the humidex uses a dew point of 7 °C (45 °F) as a base, whereas the heat index uses a dew point base of 14 °C (57 °F). Further, the heat index uses heat balance equations which account for many variables other than vapor pressure, which is used exclusively in the humidex calculation. A joint committee formed by the United States and Canada to resolve differences has since been disbanded.

In the summer of 1979, while employed by National Oceanic and Atmospheric Association (NOAA) and between semesters at Saint Louis University, Daniel J Mosley co-developed the FORTRAN program that calculated the heat humidity index, first termed the "Humidex."

He incorporated  seven indices in the program based on Steadman's work. He did this while progressing towards his PhD in Biology.

## Definition

The heat index of a given combination of (dry-bulb) temperature and humidity is defined as the dry-bulb temperature which would feel the same if the water vapor pressure were 1.6 kPa. Quoting Steadman, "Thus, for instance, an apparent temperature of 24 °C (75 °F) refers to the same level of sultriness, and the same clothing requirements, as a dry-bulb temperature of 24 °C (75 °F) with a vapor pressure of 1.6 kPa."

This vapor pressure corresponds for example to an air temperature of 29 °C (84 °F) and relative humidity of 40% in the sea-level psychrometric chart, and in Steadman's table at 40% RH the apparent temperature is equal to the true temperature between 26–31 °C (79–88 °F). At standard atmospheric pressure (1.01325 kPa), this baseline also corresponds to a dew point of 14 °C (57 °F) and a mixing ratio of 0.01 (10 g of water vapor per kilogram of dry air).

A given value of relative humidity causes larger increases in the heat index at higher temperatures. For example, at approximately 27 °C (81 °F), the heat index will agree with the actual temperature if the relative humidity is 45%, but at 43 °C (109 °F), any relative-humidity reading above 18% will make the heat index higher than 43 °C.

It has been suggested that the equation described is valid only if the temperature is 27 °C (81 °F) or more. The relative humidity threshold, below which a heat index calculation will return a number equal to or lower than the air temperature (a lower heat index is generally considered invalid), varies with temperature and is not linear. The threshold is commonly set at an arbitrary 40%.

The heat index and its counterpart the humidex both take into account only two variables, shade temperature and atmospheric moisture (humidity), thus providing only a limited estimate of thermal comfort. Additional factors such as wind, sunshine and individual clothing choices also affect perceived temperature; these factors are parameterized as constants in the heat index formula. Wind, for example, is assumed to be 5 knots (9.3 km/h). Wind passing over wet or sweaty skin causes evaporation and a wind chill effect that the heat index does not measure. The other major factor is sunshine; standing in direct sunlight can add up to 15 °F (8.3 °C) to the apparent heat compared to shade. There have been attempts to create a universal apparent temperature, such as the wet-bulb globe temperature, "relative outdoor temperature", "feels like", or the proprietary "RealFeel".

## Meteorological considerations

Outdoors in open conditions, as the relative humidity increases, first haze and ultimately a thicker cloud cover develops, reducing the amount of direct sunlight reaching the surface. Thus, there is an inverse relationship between maximum potential temperature and maximum potential relative humidity. Because of this factor, it was once believed that the highest heat index reading actually attainable anywhere on Earth was approximately 71 °C (160 °F). However, in Dhahran, Saudi Arabia on July 8, 2003, the dew point was 35 °C (95 °F) while the temperature was 42 °C (108 °F), resulting in a heat index of 81 °C (178 °F).  On August 28, 2024, a weather station in southern Iran recorded a heat index of 82.2 °C (180.0 °F), which will be a new record if confirmed.

The human body requires evaporative cooling to prevent overheating. Wet-bulb temperature and wet-bulb globe temperature are used to determine the ability of a body to eliminate excess heat.  A sustained wet-bulb temperature of about 35 °C (95 °F) can be fatal to healthy people; at this temperature our bodies switch from shedding heat to the environment, to gaining heat from it. Thus a wet bulb temperature of 35 °C (95 °F) is the threshold beyond which the body is no longer able to adequately cool itself.

## Table of values

The table below is from the U.S. National Oceanic and Atmospheric Administration. The columns begin at 80 °F (27 °C), but there is also a heat index effect at 79 °F (26 °C) and similar temperatures when there is high humidity.

For example, if the air temperature is 96 °F (36 °C) and the relative humidity is 65%, the heat index is 121 °F (49 °C)

## Effects of the heat index (shade values)

Exposure to full sunshine can increase heat index values by up to 8 °C (14 °F).

## Formula

There are many formulas devised to approximate the original tables by Steadman. Anderson et al. (2013), NWS (2011), Jonson and Long (2004), and Schoen (2005) have lesser residuals in this order. The former two are a set of polynomials, but the third one is by a single formula with exponential functions.

The formula below approximates the heat index in degrees Fahrenheit, to within ±1.3 °F (0.7 °C). It is the result of a multivariate fit (temperature equal to or greater than 80 °F (27 °C) and relative humidity equal to or greater than 40%) to a model of the human body. This equation reproduces the above NOAA National Weather Service table (except the values at 90 °F (32 °C) & 45%/70% relative humidity vary unrounded by less than ±1, respectively).

HI=c1+c2T+c3R+c4TR+c5T2+c6R2+c7T2R+c8TR2+c9T2R2

where

HI = heat index (in degrees Fahrenheit)

T = ambient dry-bulb temperature (in degrees Fahrenheit)

R = relative humidity (percentage value between 0 and 100)

c1=−42.379,c2=2.04901523,c3=10.14333127,c4=−0.22475541,c5=−6.83783×10−3,c6=−5.481717×10−2,c7=1.22874×10−3,c8=8.5282×10−4,c9=−1.99×10−6.

The following coefficients can be used to determine the heat index when the temperature is given in degrees Celsius, where

HI = heat index (in degrees Celsius)

T = ambient dry-bulb temperature (in degrees Celsius)

R = relative humidity (percentage value between 0 and 100)

c1=−8.78469475556,c2=1.61139411,c3=2.33854883889,c4=−0.14611605,c5=−0.012308094,c6=−0.0164248277778,c7=2.211732×10−3,c8=7.2546×10−4,c9=−3.582×10−6.

An alternative set of constants for this equation that is within ±3 °F (1.7 °C) of the NWS master table for all humidities from 0 to 80% and all temperatures between 70 and 115 °F (21–46 °C) and all heat indices below 150 °F (66 °C) is:

c1=0.363445176,c2=0.988622465,c3=4.777114035,c4=−0.114037667,c5=−8.50208×10−4,c6=−2.0716198×10−2,c7=6.87678×10−4,c8=2.74954×10−4,c9=0.

A further alternate is this:

HI=c1+c2T+c3R+c4TR+c5T2+c6R2+c7T2R+c8TR2+c9T2R2++c10T3+c11R3+c12T3R+c13TR3+c14T3R2+c15T2R3+c16T3R3

where

c1=16.923,c2=0.185212,c3=5.37941,c4=−0.100254,c5=9.41695×10−3,c6=7.28898×10−3,c7=3.45372×10−4,c8=−8.14971×10−4,c9=1.02102×10−5,c10=−3.8646×10−5,c11=2.91583×10−5,c12=1.42721×10−6,c13=1.97483×10−7,c14=−2.18429×10−8,c15=8.43296×10−10,c16=−4.81975×10−11.

For example, using this last formula, with temperature 90 °F (32 °C) and relative humidity (RH) of 85%, the result would be: 114.9 °F (46.1 °C).

## Limitations

The heat index does not work well with extreme conditions, like supersaturation of air, when the air is more than 100% saturated with water. David Romps, a physicist and climate scientist at the University of California, Berkeley and his graduate student Yi-Chuan Lu, found that the heat index was underestimating the severity of intense heat waves, such as the 1995 Chicago heat wave.

Other issues with the heat index include the unavailability of precise humidity data in many geographical regions, the assumption that the person is healthy, and the assumption that the person has easy access to water and shade.
