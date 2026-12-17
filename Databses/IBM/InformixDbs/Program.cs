using IBM.Data.Db2;

var password = Environment.GetEnvironmentVariable("INFORMIX_PASSWORD");
if (string.IsNullOrEmpty(password))
{
    Console.Error.WriteLine("Set the INFORMIX_PASSWORD environment variable before running.");
    return 1;
}

var Server = "";
var Database = "";
var UserID = "";

var connectionString = new DB2ConnectionStringBuilder
{
    Server = Server,
    Database = Database,
    UserID = UserID,
    Password = password
};

try
{
    using var connection = new DB2Connection(connectionString.ConnectionString);
    connection.Open();

    using var command = connection.CreateCommand();
    command.CommandText = "SELECT * FROM stations WHERE station = ?";
    command.Parameters.Add(new DB2Parameter { Value = "PAE" });

    using var reader = command.ExecuteReader();
    var rowCount = 0;
    while (reader.Read())
    {
        rowCount++;
        Console.WriteLine($"Row {rowCount}:");
        for (var i = 0; i < reader.FieldCount; i++)
        {
            Console.WriteLine($"  {reader.GetName(i)}: {(reader.IsDBNull(i) ? "NULL" : reader.GetValue(i))}");
        }
    }

    Console.WriteLine($"{rowCount} row(s) returned.");
    return 0;
}
catch (DB2Exception ex)
{
    Console.Error.WriteLine($"Database query failed: {ex.Message}");
    return 1;
}
