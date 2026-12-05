# per model/arm: LLM calls, cut-offs, unclosed thinking, leaked "thought"/"Thinking Process" answers, unparsable, stale skips, end reasons
cd /mnt/brain5/scratch/rajdeepm/cse595_project/stage2/$1
for m in qwen35_9b gemma4_12b; do for c in $(ls $m 2>/dev/null | grep -v "\."); do
  f=$(ls $m/$c/*/run.log 2>/dev/null); [ -z "$f" ] && continue
  t=$(sed "s/\x1b\[[0-9;]*m//g" $f)
  calls=$(echo "$t" | grep -cE "\[p2f\] thinking chars=|Now Executing")
  think=$(echo "$t" | grep -c "\[p2f\] thinking chars=")
  cut=$(echo "$t" | grep -c "\[p2f\] llm cut off")
  uncl=$(echo "$t" | grep -c "\[p2f\] thinking unclosed")
  leak=$(echo "$t" | grep -cE "answer='(thought|Thinking Process|<\|channel)")
  nop=$(echo "$t" | grep -cE "can not be parsed")
  stale=$(echo "$t" | grep -c "stale speech events skipped")
  skip=$(echo "$t" | grep -c "talk turn skipped")
  rcut=$(echo "$t" | grep -c "reason=cut off"); rbare=$(echo "$t" | grep -c "reason=bare thought"); runcl=$(echo "$t" | grep -c "reason=unclosed")
  tb=$(echo "$t" | grep -c "Traceback")
  succ=$(echo "$t" | grep -E "task_state_success" | awk '{print $2}' | tr "\n" " ")
  echo "$m $c: planner_steps=$calls thinking_calls=$think cutoffs=$cut unclosed=$uncl leaked=$leak unparsed=$nop stale_skips=$stale talk_skipped=$skip drop_reasons=cut:$rcut/bare:$rbare/unclosed:$runcl tracebacks=$tb success=[$succ]"
done; done
