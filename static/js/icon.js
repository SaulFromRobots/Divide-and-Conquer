export function renderIcons() {
	[...document.getElementsByClassName("icon")].map(async iconElement => {
		iconElement.style.width = iconElement.style.height;
		iconElement.ariaHidden = "true";
		iconElement.style.textAlign = "center";
		iconElement.style.lineHeight = "1.15";
		iconElement.style.fontWeight = "bold";
		iconElement.style.backgroundColor = "black";
		iconElement.style.borderRadius = "50%";
		iconElement.style.fontSize = iconElement.style.width.replace(/^([\d.]+)/, (_, n) => n * 0.8);
		const user_id = iconElement.attributes["data-user"].value || "self";
		const result = await apiGet("/users/"+user_id);
		if (result.ok) {
			const {Color, Name} = result.data;
			iconElement.style.backgroundColor = "#"+Color;
			iconElement.innerText = Name[0];
			const r = parseInt(Color.slice(0, 2), 16);
			const g = parseInt(Color.slice(2, 4), 16);
			const b = parseInt(Color.slice(4, 6), 16);
			iconElement.style.color = (r * 299 + g * 587 + b * 114) / 1000 > 128 ? "black" : "white";
		} else {
			console.error(`Something went wrong while generating user ${user_id}'s icon`);
		}
	})
}
