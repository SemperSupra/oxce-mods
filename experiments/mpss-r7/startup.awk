# Invoke: awk -F '\t' -v require_companion=0|1 -f startup.awk SINGLE_FRESH_LOG
# Qualification is ordered stock startup markers only, not a menu/playback witness.
BEGIN {stage=0; loaded=0; sf=0; fixture=0; bad=0}
$2=="[ERROR]" && $3 ~ /(^|[[:space:]])(signal-frontier|mpss-fixture)([[:space:]]|$)/ {bad=1}
$2=="[INFO]" && $3=="Loading data..." {stage=0;loaded=1;sf=0;fixture=0;bad=0;next}
$2=="[INFO]" && $3=="Active mods:" {stage=(loaded ? 1 : 0);sf=0;fixture=0;next}
$2=="[INFO]" && stage==1 && $3 ~ /^- signal-frontier v[^[:space:]]+/ {sf=1;next}
$2=="[INFO]" && stage==1 && $3 ~ /^- mpss-fixture v[^[:space:]]+/ {fixture=1;next}
$2=="[INFO]" && $3=="Data loaded successfully." {stage=(stage==1 && sf && fixture==require_companion && !bad ? 2 : 0);next}
$2=="[INFO]" && $3=="Language loaded successfully." {stage=(stage==2 ? 3 : 0);next}
$2=="[INFO]" && $3=="OpenXcom started successfully!" {stage=(stage==3 ? 4 : 0)}
END {exit(stage==4 && !bad ? 0 : 1)}
