#!/usr/bin/env bash
# core.sh — Core loop and prompt logic for ralph
# Sourced by ralph.sh — not executable standalone.

# Parse YAML frontmatter from a markdown file.
# Args: $1 = file path
# Sets associative array RALPH_FRONTMATTER with key-value pairs.
# Returns 0 if frontmatter was found, 1 otherwise.
declare -gA RALPH_FRONTMATTER
_ralph_parse_frontmatter() {
    local file="$1"
    RALPH_FRONTMATTER=()

    # Check if file starts with ---
    local first_line
    first_line=$(head -1 "$file")
    if [[ "$first_line" != "---" ]]; then
        return 1
    fi

    # Extract frontmatter block (between first and second ---)
    local in_frontmatter=false
    local line_num=0
    while IFS= read -r line; do
        line_num=$((line_num + 1))
        if [[ $line_num -eq 1 ]]; then
            in_frontmatter=true
            continue
        fi
        if [[ "$in_frontmatter" == true && "$line" == "---" ]]; then
            break
        fi
        if [[ "$in_frontmatter" == true && "$line" =~ ^([a-zA-Z_][a-zA-Z0-9_-]*):[[:space:]]*(.*) ]]; then
            local key="${BASH_REMATCH[1]}"
            local value="${BASH_REMATCH[2]}"
            # Trim quotes if present
            value="${value#\"}"
            value="${value%\"}"
            value="${value#\'}"
            value="${value%\'}"
            RALPH_FRONTMATTER["$key"]="$value"
        fi
    done < "$file"

    [[ ${#RALPH_FRONTMATTER[@]} -gt 0 ]]
}

# Strip YAML frontmatter from file content.
# Args: $1 = file path
# Prints file content without frontmatter.
_ralph_strip_frontmatter() {
    local file="$1"
    local first_line
    first_line=$(head -1 "$file")
    if [[ "$first_line" != "---" ]]; then
        cat "$file"
        return
    fi
    # Skip everything up to and including the second ---
    awk 'BEGIN{c=0} /^---$/{c++; if(c==2){found=1; next}} found{print}' "$file"
}

# Resolve a prompt file: user override (~/.ralph/<type>/<name>.md) or default.
# Args: $1 = type (agents|modes), $2 = name
# Prints the resolved file path, or empty string if not found.
_ralph_resolve_prompt() {
    local type="$1"
    local name="$2"
    local user_path="$HOME/.ralph/${type}/${name}.md"
    local default_path="${RALPH_DIR}/prompts/${type}/${name}.md"

    if [[ -f "$user_path" ]]; then
        echo "$user_path"
    elif [[ -f "$default_path" ]]; then
        echo "$default_path"
    else
        echo ""
    fi
}

# Compose a prompt from agent + mode, substituting named placeholders.
# Args: $1 = agent name, $2 = mode name, $3 = mode arg (project path or work item)
#       $4 = "true" if this is the final step in the pipeline (appends completion check)
# Prints the composed prompt to stdout.
_ralph_compose_prompt() {
    local agent_name="$1"
    local mode_name="$2"
    local mode_arg="${3:-}"
    local is_final_step="${4:-false}"

    local agent_file mode_file
    agent_file=$(_ralph_resolve_prompt "agents" "$agent_name")
    mode_file=$(_ralph_resolve_prompt "modes" "$mode_name")

    if [[ -z "$agent_file" ]]; then
        echo "ERROR: Agent prompt not found: $agent_name" >&2
        return 1
    fi
    if [[ -z "$mode_file" ]]; then
        echo "ERROR: Mode prompt not found: $mode_name" >&2
        return 1
    fi

    local prompt
    prompt="$(_ralph_strip_frontmatter "$agent_file")"$'\n\n'"$(cat "$mode_file")"

    # Substitute named placeholders
    prompt="${prompt//\{\{agent\}\}/$agent_name}"

    # Mode-specific arg placeholder
    case "$mode_name" in
        taskfile) prompt="${prompt//\{\{project\}\}/$mode_arg}" ;;
        azdo)    prompt="${prompt//\{\{workitem\}\}/$mode_arg}" ;;
    esac

    # Inject step context from previous steps
    local step_context=""
    if [[ -f .ralph-step-context ]]; then
        step_context=$'\n## Context from Previous Steps\n'"$(cat .ralph-step-context)"
    fi
    prompt="${prompt//\{\{context\}\}/$step_context}"

    # Append completion check prompt for the final step
    if [[ "$is_final_step" == true ]]; then
        local completion_file
        completion_file=$(_ralph_resolve_prompt "system" "completion")
        if [[ -n "$completion_file" ]]; then
            prompt="${prompt}"$'\n\n'"$(cat "$completion_file")"
        fi
    fi

    echo "$prompt"
}

# Check result text for status signals.
# Args: $1 = result text
# Returns: 0 = COMPLETE, 1 = ERROR, 2 = continue
_ralph_check_status() {
    local result_text="$1"

    if echo "$result_text" | grep -q '<status>COMPLETE</status>' 2>/dev/null; then
        return 0
    fi

    if echo "$result_text" | grep -q '<status>ERROR' 2>/dev/null; then
        RALPH_ERROR_MSG=$(echo "$result_text" | grep -o '<status>ERROR[^<]*</status>' | head -1 | sed 's/<[^>]*>//g')
        return 1
    fi

    return 2
}

# Run the main ralph loop.
# Uses globals: RALPH_MODE, RALPH_STEPS[], RALPH_ITERATIONS, RALPH_HARNESS,
#               RALPH_VERBOSE, RALPH_INTERACTIVE, RALPH_PAUSE, RALPH_TARGET,
#               RALPH_CLAUDE_MODE, RALPH_DIR
_ralph_run_loop() {
    # Auto-detect azdo mode from AB#nnn pattern
    if [[ "$RALPH_MODE" == "taskfile" && -n "$RALPH_TARGET" && "$RALPH_TARGET" =~ ^AB#[0-9]+ ]]; then
        RALPH_MODE="azdo"
    fi

    # Ensure progress.md exists for taskfile mode
    if [[ "$RALPH_MODE" == "taskfile" && -n "$RALPH_TARGET" && -d "$RALPH_TARGET" && ! -f "$RALPH_TARGET/progress.md" ]]; then
        touch "$RALPH_TARGET/progress.md"
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] Created $RALPH_TARGET/progress.md"
    fi

    # Clean up any stale signal files
    rm -f .ralph-pause .ralph-stop

    local tmpfile
    tmpfile=$(mktemp)
    trap "rm -f '$tmpfile' .ralph-pause .ralph-stop .ralph-step-context" RETURN

    for ((i = 1; i <= RALPH_ITERATIONS; i++)); do
        # Check for signal files between iterations
        if [[ -f .ralph-stop ]]; then
            rm -f .ralph-stop
            echo "[$(date '+%Y-%m-%d %H:%M:%S')] Stopped by signal before iteration $i."
            return 0
        fi
        if [[ -f .ralph-pause ]]; then
            rm -f .ralph-pause
            RALPH_PAUSE=true
        fi

        if [[ "$RALPH_PAUSE" == true && $i -gt 1 ]]; then
            read -rp "Continue to iteration $i/$RALPH_ITERATIONS? [Y/n] " answer
            if [[ "$answer" =~ ^[Nn] ]]; then
                echo "[$(date '+%Y-%m-%d %H:%M:%S')] Stopped by user before iteration $i."
                return 0
            fi
        fi

        echo "[$(date '+%Y-%m-%d %H:%M:%S')] --- Iteration $i of $RALPH_ITERATIONS ---"

        # Clean step context at the start of each iteration
        rm -f .ralph-step-context

        # Run each step in the pipeline
        local step_count=${#RALPH_STEPS[@]}
        local step_index=0
        for step in "${RALPH_STEPS[@]}"; do
            step_index=$((step_index + 1))
            local is_final_step=false
            if [[ $step_index -eq $step_count ]]; then
                is_final_step=true
            fi

            # Resolve per-step harness and model from agent frontmatter
            local step_harness="$RALPH_HARNESS"
            local step_model=""
            local agent_file
            agent_file=$(_ralph_resolve_prompt "agents" "$step")
            if [[ -n "$agent_file" ]] && _ralph_parse_frontmatter "$agent_file"; then
                if [[ -n "${RALPH_FRONTMATTER[harness]:-}" ]]; then
                    step_harness="${RALPH_FRONTMATTER[harness]}"
                fi
                if [[ -n "${RALPH_FRONTMATTER[model]:-}" ]]; then
                    step_model="${RALPH_FRONTMATTER[model]}"
                fi
            fi

            # Log step with harness/model info
            if [[ $step_count -gt 1 ]]; then
                local step_info="$step [$step_harness"
                if [[ -n "$step_model" ]]; then
                    step_info+=", $step_model"
                fi
                step_info+="]"
                echo "[$(date '+%Y-%m-%d %H:%M:%S')]   Step: $step_info"
            else
                local step_info="[$step_harness"
                if [[ -n "$step_model" ]]; then
                    step_info+=", $step_model"
                fi
                step_info+="]"
                echo "[$(date '+%Y-%m-%d %H:%M:%S')]   $step_info"
            fi

            # Select harness run function for this step
            local run_fn
            case "$step_harness" in
                pi)    run_fn="_ralph_run_pi" ;;
                claude) run_fn="_ralph_run_claude" ;;
                *)
                    echo "ERROR: Unknown harness: $step_harness" >&2
                    return 1
                    ;;
            esac

            local prompt
            if ! prompt=$(_ralph_compose_prompt "$step" "$RALPH_MODE" "$RALPH_TARGET" "$is_final_step"); then
                echo "[$(date '+%Y-%m-%d %H:%M:%S')] $prompt"
                return 1
            fi

            local iter_start
            iter_start=$(date +%s)

            RALPH_RESULT_TEXT=""
            $run_fn "$prompt" "$tmpfile" "$iter_start" "$step" "$step_model"

            # Detect harness failure (no output produced)
            if [[ "$RALPH_INTERACTIVE" != true && ! -s "$tmpfile" ]]; then
                echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: Harness produced no output for step '$step' (harness=$step_harness, model=${step_model:-default})" >&2
                return 1
            fi

            if [[ "$RALPH_INTERACTIVE" == true ]]; then
                echo "[$(date '+%Y-%m-%d %H:%M:%S')] Interactive session ended."
                return 0
            fi

            local status=0
            _ralph_check_status "$RALPH_RESULT_TEXT" || status=$?

            # ERROR from any step halts immediately
            if [[ $status -eq 1 ]]; then
                echo "[$(date '+%Y-%m-%d %H:%M:%S')] $RALPH_ERROR_MSG"
                return 1
            fi

            # COMPLETE only honoured from the final step
            if [[ $status -eq 0 && "$is_final_step" == true ]]; then
                echo "[$(date '+%Y-%m-%d %H:%M:%S')] Plan completed, exiting."
                return 0
            fi
            # otherwise continue to next step/iteration
        done
    done

    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Reached max iterations ($RALPH_ITERATIONS) without completion."
    return 1
}
