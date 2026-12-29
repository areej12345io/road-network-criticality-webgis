
import re


def identify_intent(message: str) -> dict:
    """Identify the user's question using deterministic NLP rules."""

    text = message.lower().strip()

    # Cut-set detail
    cut_match = re.search(
        r"(?:cut[\s-]*set|cutset)\s*(?:number|id|#)?\s*(\d+)",
        text
    )

    if cut_match:
        return {
            "intent": "cut_set_detail",
            "cut_set_id": cut_match.group(1)
        }

    # Greetings
    if re.search(r"\b(hello|hi|hey|good morning|good evening)\b", text):
        return {"intent": "greeting"}

    # Help
    if re.search(r"\b(help|what can you do|capabilities)\b", text):
        return {"intent": "help"}

    # Population
    if re.search(r"\b(population|people|inhabitants|residents)\b", text):
        return {"intent": "population"}

    # Cut sets
    if re.search(r"\b(cut sets|cut-set|cutset|minimal cut)\b", text):
        return {"intent": "cut_sets"}

    # Bridge roads
    if re.search(r"\b(bridge roads|single.link bridges|bridges)\b", text):
        return {"intent": "bridge_roads"}

    # Vulnerability
    if re.search(
        r"\b(vulnerab\w*|most affected|highest impact|worst case)\b",
        text
    ):
        return {"intent": "vulnerability"}

    # Efficiency loss
    if re.search(r"\b(efficiency|efficiency loss|network efficiency)\b", text):
        return {"intent": "efficiency"}

    # Criticality
    if re.search(
        r"\b(criticality|critical roads|very high|high critical)\b",
        text
    ):
        return {"intent": "criticality"}

    # Network size and road count
    if re.search(
        r"\b(network|road network|roads?|nodes?|edges?|links?)\b",
        text
    ):
        if re.search(
            r"\b(how many|number|total|count|size|large|there|in bonn)\b",
            text
        ):
            return {"intent": "network_summary"}
    # Algorithm and methodology
    if re.search(
        r"\b(algorithm|methodology|method|approach|technique|how did you identify|how are.*found)\b",
        text
    ):
        return {"intent": "algorithm"}

    return {"intent": "unknown"}




def generate_response(message: str, data: dict) -> dict:
    """Generate an answer using verified project analysis data."""

    detected = identify_intent(message)
    intent = detected["intent"]

    if intent == "greeting":
        answer = (
            "Hello! I am the Bonn Road Resilience Assistant. "
            "I can help you explore road criticality, network vulnerability, "
            "population impacts and minimal cut sets."
        )

    elif intent == "help":
        answer = (
            "You can ask me about network statistics, road criticality, "
            "bridge roads, efficiency loss, vulnerable roads, population "
            "impacts and individual minimal cut sets."
        )

    elif intent == "network_summary":
        answer = (
            f"The Bonn road network contains {data['nodes']:,} nodes "
            f"and {data['directed_edges']:,} directed edges. "
            f"The research analysis includes "
            f"{data['analysis_roads']:,} roads."
        )

    elif intent == "population":
        answer = (
            f"The population represented in the road-network analysis "
            f"is {data['total_population']:,} people."
        )

    elif intent == "criticality":
        counts = data["summary"]["criticality_distribution"]

        answer = (
            f"Criticality distribution across {data['summary']['total_analysis_roads']:,} roads:\n"
            f"• Very High: {counts.get('Very High', 0):,}\n"
            f"• High: {counts.get('High', 0):,}\n"
            f"• Lower / Not Identified: "
            f"{counts.get('Lower / Not Identified', 0):,}"
        )

    elif intent == "bridge_roads":
        answer = (
            f"The analysis identifies "
            f"{data['summary']['bridge_roads']:,} single-link bridge roads. "
            "These roads are structurally important because removing one "
            "can disconnect part of the network."
        )

    elif intent == "efficiency":
        summary = data["summary"]

        answer = (
            f"Mean efficiency loss: "
            f"{summary['mean_efficiency_loss_percentage']}%.\n"
            f"Maximum efficiency loss: "
            f"{summary['maximum_efficiency_loss_percentage']}%."
        )

    elif intent == "vulnerability":
        records = data["vulnerability"]

        if records:
            top = records[0]

            road_name = top.get("road_name")

            if not road_name:
                road_name = (
                    f"the road connecting nodes "
                    f"{top.get('from_node')} and {top.get('to_node')}"
                )

            answer = (
                f"The most vulnerable road identified is {road_name}. "
                f"Its efficiency loss is "
                f"{top.get('efficiency_loss_percentage')}%. "
                f"Vulnerability rank: "
                f"{top.get('vulnerability_rank', 'Not available')}."
            )
        else:
            answer = "No vulnerability records are available."

    elif intent == "cut_sets":
        answer = (
            f"The analysis identifies "
            f"{data['summary']['cut_set_records']:,} minimal cut-set records. "
            "A minimal cut set is a smallest set of road links whose "
            "removal disconnects the network."
        )

    elif intent == "cut_set_detail":
        answer = (
            f"You requested details for cut set "
            f"{detected['cut_set_id']}. "
            "Individual cut-set details will be connected in the next step."
        )

    elif intent == "algorithm":
        answer = (
            "This project uses a graph-theory-based critical-link "
            "identification approach based on Vodák et al. (2019). "
            "The road network is represented as a graph, where "
            "intersections are nodes and roads are edges. "
            "The analysis identifies critical roads using network "
            "connectivity, minimal cut sets, bridge-road detection, "
            "network-efficiency loss and population disconnection. "
            "These measures help assess the structural importance "
            "and vulnerability of roads in Bonn."
        )

    else:
        answer = (
            "I couldn't confidently identify that question. "
            "Try asking about network size, criticality, bridge roads, "
            "efficiency loss, vulnerability or cut sets."
        )
    return {
        "answer": answer,
        "intent": intent,
        "cut_set_id": detected.get("cut_set_id")
    }