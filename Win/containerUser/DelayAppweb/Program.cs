using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Principal;

var builder = WebApplication.CreateBuilder(args);

// Add services to the container.
// Learn more about configuring OpenAPI at https://aka.ms/aspnet/openapi
builder.Services.AddOpenApi();

var app = builder.Build();

// Configure the HTTP request pipeline.
if (app.Environment.IsDevelopment())
{
    app.MapOpenApi();
}

app.UseHttpsRedirection();

var summaries = new[]
{
    "Freezing", "Bracing", "Chilly", "Cool", "Mild", "Warm", "Balmy", "Hot", "Sweltering", "Scorching"
};

app.MapGet("/weatherforecast", () =>
{
    var forecast =  Enumerable.Range(1, 5).Select(index =>
        new WeatherForecast
        (
            DateOnly.FromDateTime(DateTime.Now.AddDays(index)),
            Random.Shared.Next(-20, 55),
            summaries[Random.Shared.Next(summaries.Length)]
        ))
        .ToArray();
    return forecast;
})
.WithName("GetWeatherForecast");

app.MapGet("/info", () =>
{
    var asm = Assembly.GetExecutingAssembly();
    var asmName = asm.GetName();
    var infoVersion = asm.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion;
    var windowsIdentity = OperatingSystem.IsWindows() ? WindowsIdentity.GetCurrent().Name : null;

    return new
    {
        User = $"{Environment.UserDomainName}\\{Environment.UserName}",
        WindowsIdentity = windowsIdentity,
        Environment.IsPrivilegedProcess,
        Environment.MachineName,
        Environment.ProcessId,
        Environment.ProcessPath,
        AssemblyName = asmName.Name,
        AssemblyVersion = asmName.Version?.ToString(),
        InformationalVersion = infoVersion,
        RuntimeInformation.FrameworkDescription,
        RuntimeInformation.OSDescription
    };
})
.WithName("GetInfo");

app.Run();

record WeatherForecast(DateOnly Date, int TemperatureC, string? Summary)
{
    public int TemperatureF => 32 + (int)(TemperatureC / 0.5556);
}
