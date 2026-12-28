function gsearch() {
    var container = document.getElementById("gsearch");
    var form = document.createElement("form");
    form.action = "https://www.google.com/search";
    form.appendChild(document.createTextNode("Search this manual "));
    var query = document.createElement("input");
    query.name = "as_q";
    query.size = 30;
    form.appendChild(query);
    var submit = document.createElement("input");
    submit.type = "submit";
    submit.value = "Google it";
    form.appendChild(submit);
    var site = document.createElement("input");
    site.type = "hidden";
    site.name = "as_sitesearch";
    site.value = window.location.protocol + "//" + window.location.host +
        window.location.pathname.replace(/[^/]*$/, "");
    form.appendChild(site);
    container.textContent = "";
    container.appendChild(form);
}
