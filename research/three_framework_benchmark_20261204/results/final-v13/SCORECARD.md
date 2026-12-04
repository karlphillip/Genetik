# Three-framework autonomous symbolic discovery benchmark

Base SHA: `8a502dad3ce5c2796ab1ff84624e1173adefe296`. Recovery threshold: held-out RMSE / max(1, training-target RMS) ≤ 1e-06.

Missing equations are no recovery and remain in the denominator of four per task/framework. Pair ties use absolute normalized-error difference ≤ 1e-12.

## Recovery counts

| Task | Genetik | PySR | PyOperon |
|---|---:|---:|---:|
| polynomial | 2/4 | 2/4 | 0/4 |
| rational | 0/4 | 0/4 | 0/4 |
| sinusoidal | 4/4 | 4/4 | 0/4 |
| mixed | 2/4 | 0/4 | 1/4 |
| interaction | 3/4 | 4/4 | 2/4 |

## Search rows

Node count treats each signed numeric literal as one terminal; each variable is one terminal; arithmetic and function operators count as one node.

| Task | Seed | Framework | Nodes | Process status | Equation saved | Recovery | NRMSE | Startup s | Elapsed s | Process-tree CPU s | Native evaluations (unit) | Domain | Exact/domain structure | Genetik initializer improved | Equation |
|---|---:|---|---:|---|---|---|---:|---|---:|---:|---|---|---|---|---|
| polynomial | 84126001 | Genetik | 24 | completed | yes | no | 4.45820420182e-06 | 0.000524558 | 100.18469936202746 | 77.6 | 15766 (candidate fitness evaluations; LM and loss counters separately) | invalid | uncertain | not offered | `((sin(sin((x0 * 0.77368857691909854))) / (x0 * 0.7053371933193362)) + ((x0 * 0.90000719858566947) + sin(((((x0 * (-0.43439894067070772)) - 1.7163610104472153e-05) * x0) - 7.293332565519667))))` |
| polynomial | 84126001 | PySR | 18 | timed_out | yes | no | 0.000927305893536 | not measured | 120.03194264008198 | 5.270569 | not exposed | valid_no_source_divisors | no | not offered | `sin(sin(x0 + 0.5870492458825238) * 1.0578293511473773) + ((-0.3303541653206312 - sin((x0 * 0.8381708467228274) + -0.02822419131138143)) + x0)` |
| polynomial | 84126001 | PyOperon | 33 | completed | yes | no | 4.69079917577e-05 | 1.88447 | 100.21612734696828 | 85.91 | 236078 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `((((((((-0.00835499167442322) * x0) + 0.16174565255641937) + (-0.66129624843597412)) + 0.58799642324447632) + (-0.16174574196338654)) * (((-11.94490051269531250) * x0) - 2.95476174354553223)) + sin((0.03337411582469940 - (((((-0.49081474542617798) * x0) + 0.16174493730068207) + (-0.16198202967643738)) * sin(((-1.11707091331481934) * x0))))))` |
| polynomial | 84126002 | Genetik | 25 | completed | yes | yes | 5.64116985794e-07 | 0.000791701 | 100.19837497896515 | 85.75 | 15849 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `((sin(((x0 * (-1.3214307946239128)) - ((-0.16550888141229592) - x0))) + ((x0 * ((x0 * (-0.1256053998178753)) * (x0 + (-2.4846135274649139)))) + sin(6.0163315035222205))) * ((-2.5266852806325648) - x0))` |
| polynomial | 84126002 | PySR | 21 | timed_out | yes | yes | 2.70766477634e-16 | not measured | 120.03251028305385 | 6.363937999999999 | not exposed | valid_no_source_divisors | no | not offered | `((((((x0 * x0) * x0) * 0.006590888605986529) + 0.04943166454489785) * (x0 * 18.206953139976648)) + ((x0 * x0) * -0.45000000000000256)) + 0.25000000000000033` |
| polynomial | 84126002 | PyOperon | 24 | completed | yes | no | 1.74895030837e-05 | 1.88654 | 100.08689987997059 | 86.12 | 233240 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `(((0.80861657857894897 * x0) * sin(((-1.61351370811462402) * x0))) - (((-0.24999009072780609) - (0.90000468492507935 * x0)) + (sin((0.50279402732849121 * x0)) * sin(((-1.70052635669708252) * x0)))))` |
| polynomial | 84126003 | Genetik | 20 | completed | yes | no | 1.93607812755e-06 | 0.000503919 | 100.18088911601808 | 85.87 | 21988 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `((x0 + 0.24762090693609443) * ((((1.7053141618792813 * (x0 * (x0 + (-0.2483568135890277)))) + (-6.3032716894798488)) * sin((x0 * 0.070230026591741518))) + 1.0096160671545111))` |
| polynomial | 84126003 | PySR | — | timed_out | no | no |  | not measured | 120.01981005293783 | 6.709479 | not exposed | not_assessable_missing_equation | not_assessable_missing_equation | not offered | `MISSING` |
| polynomial | 84126003 | PyOperon | 35 | completed | yes | no | 8.11065478377e-05 | 1.7773 | 100.08082537294831 | 85.42 | 192995 (candidate fitness evaluations) | invalid | uncertain | not offered | `(((((((-0.05274698510766029) * x0) + 0.20939479768276215) + sin((-0.21095518767833710))) / sin(sin(((-2.12623357772827148) * x0)))) + ((sin((2.30894303321838379 * x0)) / (4.18198585510253906 * x0)) - (sin(sin(((-0.06971589475870132) * x0))) + 0.32682523131370544))) - ((-0.83032053709030151) * x0))` |
| polynomial | 84126004 | Genetik | 25 | completed | yes | yes | 1.2999052688e-14 | 0.000514767 | 100.18761388899293 | 86.11 | 22357 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `(((x0 * 0.89999999999997538) + ((x0 * (x0 * (-0.33000000000006041))) - (-0.24999999999998773))) - ((x0 * (0.11999999999980948 + (x0 * (-0.1199999999998482)))) * (x0 + (x0 * x0))))` |
| polynomial | 84126004 | PySR | 21 | timed_out | yes | yes | 1.2671087e-09 | not measured | 120.02952884009574 | 6.834279 | not exposed | valid_no_source_divisors | no | not offered | `(((x0 * -0.44999998533399427) + 0.9000000000434207) * x0) + ((((((x0 * x0) * x0) * x0) * 0.11999998467388444) + -0.04895391808785493) - -0.29895391626595924)` |
| polynomial | 84126004 | PyOperon | 38 | completed | yes | no | 7.14120904916e-05 | 1.75517 | 100.1827466620598 | 86.52 | 148969 (candidate fitness evaluations) | invalid | no | not offered | `((((((0.01543687842786312 * x0) + 0.00000137028985137) + sin(((-1.32925319671630859) * x0))) + sin((0.02870715036988258 * x0))) / ((-5.15045785903930664) * x0)) - (((((0.52819275856018066 * x0) + (-0.18984410166740417)) + sin(((-0.76625382900238037) * x0))) + 0.76032131910324097) * ((-0.00098841125145555) + ((-1.57798945903778076) * x0))))` |
| rational | 84126001 | Genetik | 24 | completed | yes | no | 7.98483395009e-06 | 0.000492781 | 100.16422521998174 | 83.4 | 24072 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `((((x0 * 0.24325891859153062) - sin(x0)) - (-0.55000874916531495)) - ((0.49037755855937604 * (sin(((x0 * (-0.83505342869435706)) - 1.2867846638680638)) - (sin(3.0283910213715544) * x0))) * x0))` |
| rational | 84126001 | PySR | 24 | timed_out | yes | no | 2.18287880862e-05 | not measured | 120.02998218801804 | 6.768417 | not exposed | valid_no_source_divisors | no | not offered | `(0.5500112891633118 - sin((0.2590814098131258 - (sin(x0) * 0.06492560234978327)) * x0)) - sin(sin(sin((0.25903997299100073 - (x0 * 1.0087978423754311)) * (x0 * 0.10422219186635318))))` |
| rational | 84126001 | PyOperon | 33 | completed | yes | no | 1.3922235272e-05 | 1.79804 | 100.09896011999808 | 85.63 | 160341 (candidate fitness evaluations) | uncertain | uncertain | not offered | `(((((0.60351490974426270 * x0) + (-0.56929260492324829)) * (((-0.09651222825050354) * x0) + 0.02527871914207935)) + (-0.17099469900131226)) / sin(((4.23797845840454102 * ((-0.05972498282790184) * x0)) - sin(((((-1.03910303115844727) * x0) + 2.38391566276550293) / ((1.21375274658203125 * x0) - (-6.79241895675659180)))))))` |
| rational | 84126002 | Genetik | 24 | completed | yes | no | 1.88903349613e-06 | 0.000510671 | 100.1903159749927 | 86.4 | 15707 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | uncertain | not offered | `(sin((((((-2.078960874622465) - x0) * 0.45642521232109046) + sin(((5.7006173179667137 - x0) * 0.748411343678409))) - sin((x0 + ((2.3279178934854126 - x0) * 1.7386649412076287))))) + 1.4243600753179564)` |
| rational | 84126002 | PySR | — | timed_out | no | no |  | not measured | 120.02897821099032 | 6.858177 | not exposed | not_assessable_missing_equation | not_assessable_missing_equation | not offered | `MISSING` |
| rational | 84126002 | PyOperon | 31 | completed | yes | no | 1.32592638895e-06 | 2.24724 | 99.8079578980105 | 81.23 | 192678 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `((sin((0.38268980383872986 * x0)) * ((0.34537589550018311 * x0) - 2.01293873786926270)) - ((((sin(((-1.29658126831054688) * x0)) * (((-0.06627397239208221) * x0) - 0.10078337043523788)) - (((-0.96025991439819336) * x0) + (-0.54997092485427856))) - (-0.68890827894210815)) * (-0.44394958019256592)))` |
| rational | 84126003 | Genetik | 24 | completed | yes | no | 1.84851138663e-06 | 0.000503022 | 100.19444276799913 | 87.31 | 18584 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `(0.54999842694692558 - ((x0 - ((((x0 + x0) * 0.011753356036670215) - (-0.95209107802026371)) * x0)) * (sin((x0 - (-2.3372740008838697))) - (((-0.067023677305477189) * x0) + (-5.2494982924431106)))))` |
| rational | 84126003 | PySR | — | timed_out | no | no |  | not measured | 120.02396671799943 | 5.842314 | not exposed | not_assessable_missing_equation | not_assessable_missing_equation | not offered | `MISSING` |
| rational | 84126003 | PyOperon | 24 | completed | yes | no | 0.00017318024567 | 1.99126 | 100.31206913699862 | 78.42 | 252519 (candidate fitness evaluations) | uncertain | no | not offered | `((sin(((-0.28630307316780090) * x0)) + ((0.00000115283592095 + (0.42840105295181274 * x0)) / sin((0.77892017364501953 * x0)))) - (sin(((-0.97365468740463257) * x0)) * (0.11788770556449890 * x0)))` |
| rational | 84126004 | Genetik | 24 | completed | yes | no | 3.34198940797e-06 | 0.000494189 | 100.16654671297874 | 86.35 | 18900 (candidate fitness evaluations; LM and loss counters separately) | uncertain | uncertain | not offered | `(((((0.09422459438998973 * x0) + (-0.22878651455759424)) + (sin(x0) * 0.034219250237736198)) * ((sin(x0) / (3.99855602535985 + sin((x0 * 0.67576666180612888)))) + x0)) + 0.55000385425035037)` |
| rational | 84126004 | PySR | 17 | timed_out | yes | no | 0.000164168017658 | not measured | 120.01848857395817 | 6.764013 | not exposed | valid_no_source_divisors | uncertain | not offered | `0.6175242751464194 - sin(((sin(x0 * -0.41006426752521363) * 0.34263014061261177) + 0.271583821826402) * ((x0 + 0.21002846359363203) * 1.1819429036262448))` |
| rational | 84126004 | PyOperon | 37 | completed | yes | no | 6.69460409999e-06 | 1.92641 | 100.07556212099735 | 85.83 | 195989 (candidate fitness evaluations) | valid_no_source_divisors | uncertain | not offered | `(sin((((4.09694147109985352 - ((-0.29151543974876404) * x0)) * (-2.20001077651977539)) + sin(((-0.28112906217575073) * x0)))) + ((((0.24451677501201630 * x0) * (-0.57185214757919312)) + ((-1.32596242427825928) * x0)) - (((((-1.24476134777069092) * x0) + (-0.58981955051422119)) - sin(((-0.91044676303863525) * x0))) - sin(0.36841613054275513))))` |
| sinusoidal | 84126001 | Genetik | 14 | completed | yes | yes | 8.02602581762e-17 | 0.000511694 | 100.19132456998341 | 76.73 | 20080 (candidate fitness evaluations; LM and loss counters separately) | valid | uncertain | not offered | `((sin(((((-0.16666666666666666) - (x0 - x0)) - x0) / 0.47619047619047616)) * (-0.90000000000000002)) + (-0.20000000000000001))` |
| sinusoidal | 84126001 | PySR | 12 | timed_out | yes | yes | 7.06683623697e-10 | not measured | 120.03947549208533 | 6.711161000000001 | not exposed | valid_no_source_divisors | no | not offered | `((sin((x0 * 2.0999999960705655) - -0.3500000009090198) - 0.27046218009625006) * 0.900000000414911) + 0.04341596130101609` |
| sinusoidal | 84126001 | PyOperon | 35 | completed | yes | no | 5.47825190957e-05 | 2.12649 | 100.61689444398507 | 76.55 | 177945 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `((((-0.79750454425811768) - (-0.80570453405380249)) + (((-0.80253577232360840) - (-0.91326445341110229)) * ((16.03045082092285156 * x0) + 0.90656137466430664))) + ((sin((0.79256749153137207 * x0)) * ((0.10924807190895081 * x0) + (-1.45393228530883789))) * (sin((0.81150072813034058 * x0)) * ((1.44614243507385254 * x0) + 0.72683858871459961))))` |
| sinusoidal | 84126002 | Genetik | 24 | completed | yes | yes | 2.00893360545e-13 | 0.00174014 | 100.20303658302873 | 76.12 | 13746 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `(((0.89999999984001089 * sin((((3.1000000000778147 * x0) - x0) - 5.9331853072752292))) - ((-6.0135935812989614e-10) * sin(sin((0.60810378209659821 + x0))))) + (((-2.2752902896454892e-10) * x0) - 0.20000000018927466))` |
| sinusoidal | 84126002 | PySR | 12 | timed_out | yes | yes | 1.19225367285e-10 | not measured | 120.04784266999923 | 6.456284999999999 | not exposed | valid_no_source_divisors | no | not offered | `(sin(((x0 + x0) + 0.3333333335516132) * 1.0499999997886174) * 0.8999999999471419) + -0.20000000011030092` |
| sinusoidal | 84126002 | PyOperon | 40 | completed | yes | no | 1.49794590203e-06 | 2.3019 | 99.67845144995954 | 74.92 | 191546 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `(sin((1.78044903278350830 * x0)) - (((((-0.75540566444396973) * x0) - 2.45710873603820801) - ((-7.37600135803222656) * x0)) * (((0.02242421172559261 * x0) - (-0.04420106858015060)) - ((sin((1.70060086250305176 * x0)) * (((-0.02261917106807232) * x0) + (-1.05441677570343018))) - ((0.00208730716258287 * x0) - sin((1.70060396194458008 * x0)))))))` |
| sinusoidal | 84126003 | Genetik | 10 | completed | yes | yes | 8.3575603331e-17 | 0.000518126 | 100.16610450902954 | 86.74 | 25064 (candidate fitness evaluations; LM and loss counters separately) | valid | no | not offered | `((-0.20000000000000001) - (sin(((-0.34999999999999998) + ((-2.1000000000000001) * x0))) / 1.1111111111111112))` |
| sinusoidal | 84126003 | PySR | 23 | timed_out | yes | yes | 4.08958916081e-10 | not measured | 120.04101992899086 | 5.863919 | not exposed | valid | no | not offered | `(sin((x0 * 2.0999999788727948) + 0.1598606465787925) / 0.5158019747101261) - ((sin(x0 + ((x0 * 0.22732927751124465) + (x0 * 0.872670685095044))) / 0.9358272603883752) - -0.20000000442172364)` |
| sinusoidal | 84126003 | PyOperon | 37 | completed | yes | no | 5.6510009705e-06 | 1.80491 | 100.03609095595311 | 85.24 | 229381 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `((((sin((1.53828406333923340 * x0)) - (-0.68856596946716309)) - (-0.25013187527656555)) - ((1.53285002708435059 - ((-0.80150711536407471) * x0)) + ((-0.29557961225509644) * x0))) - (sin((1.66503858566284180 * x0)) - (sin((0.31373745203018188 - ((-2.09995961189270020) * x0))) - (sin((-0.40513598918914795)) + ((-0.41069337725639343) * x0)))))` |
| sinusoidal | 84126004 | Genetik | 13 | completed | yes | yes | 0 | 0.000488589 | 33.4228872830281 | 28.51 | 6784 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `(sin(sin(sin((-0.20415934895454463)))) + ((-0.90000000000000002) * sin(((x0 * (-2.1000000000000001)) + (-0.34999999999999998)))))` |
| sinusoidal | 84126004 | PySR | 17 | timed_out | yes | yes | 1.20200059156e-10 | not measured | 120.03036398999393 | 6.2914200000000005 | not exposed | valid | uncertain | not offered | `sin((x0 + 0.16665270660359538) / 0.4761905380787337) + ((sin((x0 + 0.16652706530886524) / 0.47619109391365455) * -0.1000000038840855) + -0.2000000001219787)` |
| sinusoidal | 84126004 | PyOperon | 31 | completed | yes | no | 3.33420616099e-06 | 2.03086 | 100.1595305550145 | 85.53 | 203299 (candidate fitness evaluations) | valid | uncertain | not offered | `(((sin(((((-2.11373162269592285) * x0) + (-0.34999945759773254)) - sin(((-0.01373123656958342) * x0)))) - (0.01978791132569313 * x0)) - ((sin((-0.13263753056526184)) + (-0.19461488723754883)) * (sin((0.06054686754941940 * x0)) + 0.67986053228378296))) / (1.19887959957122803 / (-1.07899260520935059)))` |
| mixed | 84126001 | Genetik | 21 | completed | yes | no | 4.04649562233e-06 | 0.000538223 | 100.20222896209452 | 76.49 | 19896 (candidate fitness evaluations; LM and loss counters separately) | valid | uncertain | not offered | `(0.27136804825779848 - ((sin(((x0 - (-0.15264316890634674)) * 0.87852405833407932)) * ((-0.18806777531220659) + (sin(((-0.4178897320460912) * x0)) / 6.2937040530150128))) * (3.5406134667833271 - x0)))` |
| mixed | 84126001 | PySR | 23 | timed_out | yes | no | 3.70451505086e-05 | not measured | 120.03966644103639 | 4.6144169999999995 | not exposed | invalid | uncertain | not offered | `sin(x0 * 0.5985034317155805) * ((sin(sin(x0 * 0.9596595738528849) * 0.9596595738528849) * 0.03556055483650141) + (((sin(x0) + 0.6021281074456332) / x0) + -0.02120753318164809))` |
| mixed | 84126001 | PyOperon | 29 | completed | yes | yes | 8.69188289968e-08 | 2.2196 | 100.5608826179523 | 76.06 | 207513 (candidate fitness evaluations) | valid_no_source_divisors | uncertain | not offered | `((sin(((1.35215020179748535 * x0) - (-0.12467690557241440))) * (sin(((-0.19852176308631897) * x0)) - (sin(((-0.14779099822044373) * x0)) - ((0.07927136123180389 * x0) - (-0.32279443740844727))))) - sin((((-0.15770708024501801) * x0) + (-0.32600229978561401))))` |
| mixed | 84126002 | Genetik | 24 | completed | yes | yes | 1.06610990617e-07 | 0.000981307 | 100.20689437491819 | 77.39 | 13098 (candidate fitness evaluations; LM and loss counters separately) | valid | uncertain | not offered | `(((1.5471819026568303 + (sin(((-1.7417288421168835) + x0)) * (((-1.2184078022209577) + x0) - (x0 / 0.97415395195925958)))) * sin(sin(((-6.2120442450467648) - (x0 / (-4.8010474851200682)))))) + 0.16524474580750126)` |
| mixed | 84126002 | PySR | 24 | timed_out | yes | no | 0.000139028639326 | not measured | 120.03278403892182 | 6.795167 | not exposed | valid_no_source_divisors | uncertain | not offered | `((sin(x0) * (sin(sin(x0 - -0.012720323021123628)) * ((sin(x0) * -0.01272543447530608) * x0))) + 0.3602690974948485) + (sin(x0 * 1.1633354195820131) * 0.50311948756944)` |
| mixed | 84126002 | PyOperon | 36 | completed | yes | no | 3.95593383642e-06 | 2.04004 | 100.41742065909784 | 76.0 | 140865 (candidate fitness evaluations) | valid_no_source_divisors | uncertain | not offered | `(sin(sin(((((0.56919854879379272 * x0) - ((-0.20049220323562622) * x0)) + (-4.51408720016479492)) + sin(((-0.74078613519668579) * x0))))) * ((sin((1.21311247348785400 * x0)) - ((-0.62853491306304932) * x0)) + ((sin((0.85379344224929810 * x0)) * (-1.32878410816192627)) - ((-0.59702581167221069) * 0.72666484117507935))))` |
| mixed | 84126003 | Genetik | 22 | completed | yes | no | 2.47057813884e-06 | 0.000500174 | 100.20410607301164 | 76.56 | 13607 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | uncertain | not offered | `(sin((x0 - (0.12850240414406169 + (sin(((-0.47380936317656908) * x0)) - ((-0.55569347055257612) * x0))))) + (sin((0.6903617927711263 - (0.42087037598765525 * x0))) - 0.14826742276063465))` |
| mixed | 84126003 | PySR | 22 | timed_out | yes | no | 0.00011882099154 | not measured | 120.01890955702402 | 6.3288150000000005 | not exposed | valid | no | not offered | `((sin((x0 + x0) * 0.5819058996514306) + 0.7166048298863006) / 1.9883141929886494) + ((x0 * x0) * (((x0 * -0.0043085971394576) * x0) - 0.0026910144897267408))` |
| mixed | 84126003 | PyOperon | 35 | completed | yes | no | 1.8140970761e-05 | 1.99479 | 100.22219604195561 | 80.32 | 162849 (candidate fitness evaluations) | uncertain | uncertain | not offered | `((sin(((-1.63376176357269287) * x0)) + ((1.28082060813903809 * (sin((1.59276199340820312 * x0)) + 0.02770317718386650)) + ((-0.73111766576766968) - ((-0.17975722253322601) * x0)))) + (((sin((0.73030209541320801 * x0)) * 2.52946996688842773) - (0.82114356756210327 * x0)) / sin((0.97166663408279419 * x0))))` |
| mixed | 84126004 | Genetik | 22 | completed | yes | yes | 7.22780382967e-07 | 0.00052475 | 100.19659711699933 | 86.17 | 17907 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | uncertain | not offered | `(((sin((sin((x0 - 0.16713067962330741)) * ((-0.067597683207939449) * x0))) - (0.58669916940872824 * sin(((0.48555438532930484 * x0) - (-4.760201134079626))))) * x0) - (-0.36039853937301441))` |
| mixed | 84126004 | PySR | — | timed_out | no | no |  | not measured | 120.03558035404421 | 6.755380000000001 | not exposed | not_assessable_missing_equation | not_assessable_missing_equation | not offered | `MISSING` |
| mixed | 84126004 | PyOperon | 31 | completed | yes | no | 3.53297584201e-05 | 1.86896 | 100.05941950494889 | 85.35 | 204065 (candidate fitness evaluations) | valid_no_source_divisors | uncertain | not offered | `(((0.13511811196804047 * x0) + 0.36036607623100281) + (sin((1.34270024299621582 * x0)) * ((((((-0.30692514777183533) * x0) + 0.33578544855117798) - sin(((-0.58756279945373535) * x0))) - sin((0.57802337408065796 * x0))) - sin(((-0.29616469144821167) * x0)))))` |
| interaction | 84126001 | Genetik | 20 | completed | yes | yes | 1.5460504389e-16 | 0.000524878 | 100.19920258398633 | 76.54 | 18805 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `(0.18417968749999994 + ((x0 + (0.77777777777777934 * ((x0 - (-0.31250000000000017)) + x1))) * ((x1 - 0.31250000000000011) * sin(sin(sin((-3.6486760120977229)))))))` |
| interaction | 84126001 | PySR | 23 | timed_out | yes | yes | 1.6908641255e-16 | not measured | 120.03578705701511 | 6.186458999999999 | not exposed | valid_no_source_divisors | no | not offered | `(((x1 * ((x0 * 0.05665079759491488) + (x1 * 0.02478472395009682))) * 14.121601705337238) + ((((x1 * -2.3994677932539503e-11) + 0.08005101267016672) * x0) * -3.1230085874125346)) - -0.15` |
| interaction | 84126001 | PyOperon | 38 | completed | yes | no | 3.20781989087e-05 | 2.20389 | 99.80946419504471 | 75.51 | 218407 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `((((((0.00003540470061125 * x0) + ((-2.38862919807434082) * x1)) + sin(13.40913486480712891)) * (((((-6.97717905044555664) * x0) + ((-3.19797658920288086) * x1)) + (0.14541898667812347 * x1)) * ((-0.63450968265533447) - ((-0.68251353502273560) - (0.00000303488468489 * x1))))) + sin(0.15056726336479187)) - sin(((-0.10951285064220428) * x1)))` |
| interaction | 84126002 | Genetik | 19 | completed | yes | yes | 7.92809170151e-17 | 0.000541294 | 100.20610864297487 | 76.1 | 26840 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `((0.80000000000000004 * (0.18750000000000008 + (((x1 + x0) - (0.31250000000000006 + x0)) * x0))) + ((x1 * x1) * 0.34999999999999987))` |
| interaction | 84126002 | PySR | 21 | timed_out | yes | yes | 2.57722258627e-14 | not measured | 120.02943746303208 | 5.801988 | not exposed | valid_no_source_divisors | no | not offered | `((x0 * -0.2499999999999956) + (((x1 * x1) * 0.3499999999999189) + 0.13371194230999553)) + ((((x0 * x1) * 6.649242657371759) + 0.1353790599979069) * 0.12031445402478416)` |
| interaction | 84126002 | PyOperon | 41 | completed | yes | yes | 4.50198136552e-08 | 2.07645 | 100.64356274600141 | 74.92 | 385449 (candidate fitness evaluations) | valid_no_source_divisors | no | not offered | `((((1.07901585102081299 * x1) + (-2.08807826042175293)) + (((-0.00929683446884155) * x0) + (((-0.77970302104949951) - (1.41111493110656738 * x1)) + (((-1.36458563804626465) * x0) + 3.24199509620666504)))) + ((((2.22828602790832520 * x1) + (5.80711030960083008 * x0)) + ((-1.15851485729217529) - ((-0.31232455372810364) * x1))) * ((0.13776215910911560 * x1) + 0.19353558123111725)))` |
| interaction | 84126003 | Genetik | 25 | completed | yes | no | 0.000654815218919 | 0.000553136 | 100.222523445962 | 76.4 | 13387 (candidate fitness evaluations; LM and loss counters separately) | invalid | no | not offered | `((-6.6493562671239008) * (((((x0 + (5.7411460458406685e-08 / x1)) * (x1 + 7.9999999999993419)) * sin((-0.12059187266421782))) + ((-1.0225216361340379) + x0)) + sin(((0.32569767308863623 * x1) - (-7.8540003930785245)))))` |
| interaction | 84126003 | PySR | 23 | timed_out | yes | yes | 1.80814411149e-09 | not measured | 120.01856786001008 | 6.667471 | not exposed | valid | no | not offered | `(((x1 * ((x1 + (x0 / 0.43749999246636956)) / 1.5075349561961415)) * 1.5075349561961415) - ((x0 * 0.004126288835329938) - (0.42857143868268427 - (x0 * 0.7101594336017936)))) * 0.349999995293022` |
| interaction | 84126003 | PyOperon | 39 | completed | yes | yes | 1.40265008218e-07 | 1.85401 | 100.02793062105775 | 85.56 | 508829 (candidate fitness evaluations) | valid | no | not offered | `((((-5.60945653915405273) * x0) - ((((-0.02572908997535706) * ((-4.77595329284667969) * x0)) / 2.72822403907775879) - (((-2.22785663604736328) * x1) * ((-0.15710167586803436) * x1)))) - ((((-5.65449714660644531) * x0) - 3.54956603050231934) - (((((-0.10499131679534912) * x1) * ((-7.61967754364013672) * x0)) - 3.39956617355346680) - (0.25000000000000000 * x0))))` |
| interaction | 84126004 | Genetik | 21 | completed | yes | yes | 1.05366176617e-16 | 0.00051659 | 100.17228405096103 | 86.32 | 24508 (candidate fitness evaluations; LM and loss counters separately) | valid_no_source_divisors | no | not offered | `(((x0 * x1) + (((x1 - (x1 * 0.56250000000000022)) * x1) + (x0 - (1.3125 * (x0 - 0.1428571428571429))))) * 0.79999999999999993)` |
| interaction | 84126004 | PySR | 24 | timed_out | yes | yes | 6.3466464414e-17 | not measured | 120.03552479099017 | 6.790018 | not exposed | valid_no_source_divisors | no | not offered | `(((sin(x0) * 1.0399772478020731e-19) + ((x0 * (x1 * 0.0001171370641385572)) + (((x1 * x1) * 5.124746556061877e-5) + (x0 * -3.660533254329922e-5)))) + 2.1963199525979475e-5) * 6829.606033609558` |
| interaction | 84126004 | PyOperon | 41 | completed | yes | no | 1.20332814979e-06 | 2.04955 | 100.27336720901076 | 85.73 | 237067 (candidate fitness evaluations) | valid | uncertain | not offered | `(((0.14999872446060181 + ((-0.25000017881393433) * x0)) + ((1.41171526908874512 * x0) * (0.56614434719085693 * x1))) + (sin((((((-0.00127451599109918) * x0) - (2.59383511543273926 * x1)) / 12.90877628326416016) / 12.47887420654296875)) * (sin(((((-0.47551435232162476) * x0) - (0.20805455744266510 * x1)) / 12.90877628326416016)) - (21.72102355957031250 * x1))))` |

## Paired held-out error outcomes

Lower normalized held-out error is better; ties use the frozen 1e-12 absolute tolerance.

### polynomial
- Genetik vs PySR: 2 first-better, 0 tied, 1 second-better, 1 incomplete.
  - seed 84126001: Genetik=4.45820420182e-06; PySR=0.000927305893536; first_better.
  - seed 84126002: Genetik=5.64116985794e-07; PySR=2.70766477634e-16; second_better.
  - seed 84126003: Genetik=1.93607812755e-06; PySR=MISSING; incomplete.
  - seed 84126004: Genetik=1.2999052688e-14; PySR=1.2671087e-09; first_better.
- Genetik vs PyOperon: 4 first-better, 0 tied, 0 second-better, 0 incomplete.
  - seed 84126001: Genetik=4.45820420182e-06; PyOperon=4.69079917577e-05; first_better.
  - seed 84126002: Genetik=5.64116985794e-07; PyOperon=1.74895030837e-05; first_better.
  - seed 84126003: Genetik=1.93607812755e-06; PyOperon=8.11065478377e-05; first_better.
  - seed 84126004: Genetik=1.2999052688e-14; PyOperon=7.14120904916e-05; first_better.
- PySR vs PyOperon: 2 first-better, 0 tied, 1 second-better, 1 incomplete.
  - seed 84126001: PySR=0.000927305893536; PyOperon=4.69079917577e-05; second_better.
  - seed 84126002: PySR=2.70766477634e-16; PyOperon=1.74895030837e-05; first_better.
  - seed 84126003: PySR=MISSING; PyOperon=8.11065478377e-05; incomplete.
  - seed 84126004: PySR=1.2671087e-09; PyOperon=7.14120904916e-05; first_better.

### rational
- Genetik vs PySR: 2 first-better, 0 tied, 0 second-better, 2 incomplete.
  - seed 84126001: Genetik=7.98483395009e-06; PySR=2.18287880862e-05; first_better.
  - seed 84126002: Genetik=1.88903349613e-06; PySR=MISSING; incomplete.
  - seed 84126003: Genetik=1.84851138663e-06; PySR=MISSING; incomplete.
  - seed 84126004: Genetik=3.34198940797e-06; PySR=0.000164168017658; first_better.
- Genetik vs PyOperon: 3 first-better, 0 tied, 1 second-better, 0 incomplete.
  - seed 84126001: Genetik=7.98483395009e-06; PyOperon=1.3922235272e-05; first_better.
  - seed 84126002: Genetik=1.88903349613e-06; PyOperon=1.32592638895e-06; second_better.
  - seed 84126003: Genetik=1.84851138663e-06; PyOperon=0.00017318024567; first_better.
  - seed 84126004: Genetik=3.34198940797e-06; PyOperon=6.69460409999e-06; first_better.
- PySR vs PyOperon: 0 first-better, 0 tied, 2 second-better, 2 incomplete.
  - seed 84126001: PySR=2.18287880862e-05; PyOperon=1.3922235272e-05; second_better.
  - seed 84126002: PySR=MISSING; PyOperon=1.32592638895e-06; incomplete.
  - seed 84126003: PySR=MISSING; PyOperon=0.00017318024567; incomplete.
  - seed 84126004: PySR=0.000164168017658; PyOperon=6.69460409999e-06; second_better.

### sinusoidal
- Genetik vs PySR: 4 first-better, 0 tied, 0 second-better, 0 incomplete.
  - seed 84126001: Genetik=8.02602581762e-17; PySR=7.06683623697e-10; first_better.
  - seed 84126002: Genetik=2.00893360545e-13; PySR=1.19225367285e-10; first_better.
  - seed 84126003: Genetik=8.3575603331e-17; PySR=4.08958916081e-10; first_better.
  - seed 84126004: Genetik=0; PySR=1.20200059156e-10; first_better.
- Genetik vs PyOperon: 4 first-better, 0 tied, 0 second-better, 0 incomplete.
  - seed 84126001: Genetik=8.02602581762e-17; PyOperon=5.47825190957e-05; first_better.
  - seed 84126002: Genetik=2.00893360545e-13; PyOperon=1.49794590203e-06; first_better.
  - seed 84126003: Genetik=8.3575603331e-17; PyOperon=5.6510009705e-06; first_better.
  - seed 84126004: Genetik=0; PyOperon=3.33420616099e-06; first_better.
- PySR vs PyOperon: 4 first-better, 0 tied, 0 second-better, 0 incomplete.
  - seed 84126001: PySR=7.06683623697e-10; PyOperon=5.47825190957e-05; first_better.
  - seed 84126002: PySR=1.19225367285e-10; PyOperon=1.49794590203e-06; first_better.
  - seed 84126003: PySR=4.08958916081e-10; PyOperon=5.6510009705e-06; first_better.
  - seed 84126004: PySR=1.20200059156e-10; PyOperon=3.33420616099e-06; first_better.

### mixed
- Genetik vs PySR: 3 first-better, 0 tied, 0 second-better, 1 incomplete.
  - seed 84126001: Genetik=4.04649562233e-06; PySR=3.70451505086e-05; first_better.
  - seed 84126002: Genetik=1.06610990617e-07; PySR=0.000139028639326; first_better.
  - seed 84126003: Genetik=2.47057813884e-06; PySR=0.00011882099154; first_better.
  - seed 84126004: Genetik=7.22780382967e-07; PySR=MISSING; incomplete.
- Genetik vs PyOperon: 3 first-better, 0 tied, 1 second-better, 0 incomplete.
  - seed 84126001: Genetik=4.04649562233e-06; PyOperon=8.69188289968e-08; second_better.
  - seed 84126002: Genetik=1.06610990617e-07; PyOperon=3.95593383642e-06; first_better.
  - seed 84126003: Genetik=2.47057813884e-06; PyOperon=1.8140970761e-05; first_better.
  - seed 84126004: Genetik=7.22780382967e-07; PyOperon=3.53297584201e-05; first_better.
- PySR vs PyOperon: 0 first-better, 0 tied, 3 second-better, 1 incomplete.
  - seed 84126001: PySR=3.70451505086e-05; PyOperon=8.69188289968e-08; second_better.
  - seed 84126002: PySR=0.000139028639326; PyOperon=3.95593383642e-06; second_better.
  - seed 84126003: PySR=0.00011882099154; PyOperon=1.8140970761e-05; second_better.
  - seed 84126004: PySR=MISSING; PyOperon=3.53297584201e-05; incomplete.

### interaction
- Genetik vs PySR: 0 first-better, 3 tied, 1 second-better, 0 incomplete.
  - seed 84126001: Genetik=1.5460504389e-16; PySR=1.6908641255e-16; tie.
  - seed 84126002: Genetik=7.92809170151e-17; PySR=2.57722258627e-14; tie.
  - seed 84126003: Genetik=0.000654815218919; PySR=1.80814411149e-09; second_better.
  - seed 84126004: Genetik=1.05366176617e-16; PySR=6.3466464414e-17; tie.
- Genetik vs PyOperon: 3 first-better, 0 tied, 1 second-better, 0 incomplete.
  - seed 84126001: Genetik=1.5460504389e-16; PyOperon=3.20781989087e-05; first_better.
  - seed 84126002: Genetik=7.92809170151e-17; PyOperon=4.50198136552e-08; first_better.
  - seed 84126003: Genetik=0.000654815218919; PyOperon=1.40265008218e-07; second_better.
  - seed 84126004: Genetik=1.05366176617e-16; PyOperon=1.20332814979e-06; first_better.
- PySR vs PyOperon: 4 first-better, 0 tied, 0 second-better, 0 incomplete.
  - seed 84126001: PySR=1.6908641255e-16; PyOperon=3.20781989087e-05; first_better.
  - seed 84126002: PySR=2.57722258627e-14; PyOperon=4.50198136552e-08; first_better.
  - seed 84126003: PySR=1.80814411149e-09; PyOperon=1.40265008218e-07; first_better.
  - seed 84126004: PySR=6.3466464414e-17; PyOperon=1.20332814979e-06; first_better.

## Specialist controls

Genetik rational controls are excluded from framework standings.
- rational: status `completed`, model available, NRMSE `8.177156000511079e-17`, CPU `0.0` s, elapsed `0.2095878489781171` s, equation `(((0.55000000000000004 + ((-0.22000000000000092) * x0)) + (0.17999999999999991 * powi(x0,2))) / ((1.0 + (0.1199999999999984 * x0)) + (0.079999999999999266 * powi(x0,2))))`.
- mixed: status `completed`, model available, NRMSE `0.0006651926627204407`, CPU `0.01` s, elapsed `0.23220770002808422` s, equation `(((0.36030097472973904 + (0.56625209625070061 * x0)) + (0.057582651072046347 * powi(x0,2))) / ((1.0 + ((-0.067451211531053948) * x0)) + (0.27142802729933729 * powi(x0,2))))`.

## PyOperon native-vector discrepancies

The held-out scores in this report are computed from the exported equation using the independent assessor. The saved PyOperon native training prediction vector is a separate consistency check, not the scored representation. Nine rows exceed the frozen exported-vs-native tolerance (rtol=2e-7, atol=2e-7); the two recovered interaction rows are included. These discrepancies do not change the stored held-out scores or recovery decisions.

| Task | Seed | Recovery | Mismatched training rows | Maximum absolute difference |
|---|---:|---|---:|---:|
| polynomial | 84126001 | no | 3 | 4.09435830351e-07 |
| sinusoidal | 84126001 | no | 1 | 3.34058723572e-07 |
| interaction | 84126001 | no | 4 | 4.73612650431e-07 |
| interaction | 84126002 | yes | 13 | 6.25771470752e-07 |
| sinusoidal | 84126002 | no | 13 | 1.14330433632e-06 |
| polynomial | 84126003 | no | 1 | 5.61011446076e-07 |
| mixed | 84126003 | no | 5 | 3.62086329142e-07 |
| interaction | 84126003 | yes | 30 | 7.89897105946e-07 |
| rational | 84126004 | no | 52 | 1.205826752e-06 |

## Scorer checks

Each available exported equation was independently evaluated on training and held-out rows after the winner file was frozen. Public training prediction vectors are compared at rtol=2e-7, atol=2e-7. The two rational controls expose their vectors as `public_model_predictions`; the scorer checks all 128 training rows for each. PySR does not expose a separate startup measurement in its saved adapter record, so startup is marked not measured; elapsed time includes process startup. Structural equivalence is exact symbolic identity with source-divisor domain conditions; unproved classifications remain uncertain.
