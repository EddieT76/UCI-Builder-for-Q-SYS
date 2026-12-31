
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace PLUGCC;

internal class Program
{
	public static Regex includeRegex = new Regex("^(\t| *)--\\[\\[\\s*\\#include \\\"([^\\\"]*)\\\"\\s*\\]\\](\r?\n?|$)", RegexOptions.IgnoreCase | RegexOptions.Multiline | RegexOptions.Compiled | RegexOptions.CultureInvariant);

	public static Regex encodeRegex = new Regex("--\\[\\[\\s*\\#encode \\\"([^\\\"]*)\\\"\\s*\\]\\]", RegexOptions.IgnoreCase | RegexOptions.Multiline | RegexOptions.Compiled | RegexOptions.CultureInvariant);

	private static bool _addIncludeComments = false;

	private static bool _doSignPlugin = false;

	private static void Main(string[] args)
	{
		Console.WriteLine("Starting Compile...");
		string text = args[0];
		string text2 = args[1];
		if (args.Length > 3 && args[2] == "sign")
		{
			_doSignPlugin = true;
			Console.WriteLine("SignPlugin is true");
		}
		if (args.Length > 4 && args[3] == "verbose")
		{
			_addIncludeComments = true;
			Console.WriteLine("Output Verbose is true");
		}
		if (args.Length == 5 && args[4] == "debug")
		{
			
			Console.WriteLine("Debugger is enabled");
		}
		string directoryName = Path.GetDirectoryName(text2);
		string text3 = Path.Combine(directoryName, text + ".qplug");
		Console.WriteLine(text2);
		string code = File.ReadAllText(text2);
		string code2 = ParseIncludes(code, directoryName, "");
		code2 = ParseEncodes(code2, directoryName);
		Console.WriteLine("Writing plugin: {0}", text3);
		if (_doSignPlugin)
		{
			code2 = SignAndAppend(code2);
		}
		File.WriteAllText(text3, code2);
	}

	private static string ParseEncodes(string code, string codeFolder)
	{
		return encodeRegex.Replace(code, delegate(Match match)
		{
			string value = match.Groups[1].Value;
			value = Path.Combine(codeFolder, value);
			return match.Result(ConvertFileBase64(value));
		});
	}

	private static string ParseIncludes(string code, string codeFolder, string lastWhitespace, string recursivePath = "")
	{
		return includeRegex.Replace(code, delegate(Match match)
		{
			string text = lastWhitespace + match.Groups[1].Value;
			string value = match.Groups[2].Value;
			value = Path.Combine(codeFolder, value);
			if (File.Exists(value))
			{
				if (!recursivePath.Contains(value))
				{
					string code2 = File.ReadAllText(value);
					Console.WriteLine("Including {0}", value);
					string text2 = ParseIncludes(code2, codeFolder, text.Replace("\r", "").Replace("\n", ""), recursivePath + " >> " + value);
					if (_addIncludeComments)
					{
						text2 = "\r\n--[[ BEGIN INCLUDE " + value + " ]]\r\n" + text2 + "\r\n--[[ END INCLUDE " + value + " ]]\r\n";
					}
					StringBuilder stringBuilder = new StringBuilder();
					using (StringReader stringReader = new StringReader(text2))
					{
						while (true)
						{
							string text3 = stringReader.ReadLine();
							if (text3 == null)
							{
								break;
							}
							stringBuilder.Append(text + text3).Append("\r\n");
						}
					}
					return match.Result(stringBuilder.ToString());
				}
				return match.Result("ERROR - RECURSIVE INCLUDE: " + recursivePath + " >> " + value);
			}
			return match.Result("ERROR - NOT FOUND:: " + value);
		});
	}

	private static string ConvertFileBase64(string filePath)
	{
		string text = "";
		try
		{
			if (File.Exists(filePath))
			{
				byte[] inArray = File.ReadAllBytes(filePath);
				return Convert.ToBase64String(inArray);
			}
			return $"File {filePath} does not exist";
		}
		catch (Exception ex)
		{
			return $"Could not read {filePath} because of {ex.Message}";
		}
	}

	private static string SignAndAppend(string code)
	{
		string result = "";
		byte[] bytes = Encoding.UTF32.GetBytes(code);
		SHA256 sHA = SHA256.Create();
		using (RSACryptoServiceProvider rSACryptoServiceProvider = new RSACryptoServiceProvider())
		{
			UTF8Encoding uTF8Encoding = new UTF8Encoding();
			string codeBase = "file://" + AppContext.BaseDirectory + "x";
			string directoryName = Path.GetDirectoryName(new Uri(codeBase).LocalPath);
			rSACryptoServiceProvider.FromXmlString(File.ReadAllText(Path.Combine(directoryName, "QPLUG_Private_key.xml")));
			byte[] inArray = rSACryptoServiceProvider.SignData(bytes, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
			Console.WriteLine("Signing Plugin with QSC key...");
			StringBuilder stringBuilder = new StringBuilder(code);
			stringBuilder.Append("--[[--BEGIN CERTIFIED SIGNATURE-").Append("\r\n");
			string str = Convert.ToBase64String(inArray);
			foreach (string item in ChunkString(str, 32))
			{
				stringBuilder.Append(item).Append("\r\n");
			}
			stringBuilder.Append("------END CERTIFIED SIGNATURE-]]").Append("\r\n");
			result = stringBuilder.ToString();
		}
		return result;
	}

	private static IEnumerable<string> ChunkString(string str, int maxChunkSize)
	{
		for (int i = 0; i < str.Length; i += maxChunkSize)
		{
			yield return str.Substring(i, Math.Min(maxChunkSize, str.Length - i));
		}
	}

	public static void VerifyData(string keys, byte[] data, byte[] signature)
	{
		Debug.WriteLine("######");
		using RSACryptoServiceProvider rSACryptoServiceProvider = new RSACryptoServiceProvider();
		rSACryptoServiceProvider.FromXmlString(keys);
		bool flag = rSACryptoServiceProvider.VerifyData(data, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
		Debug.WriteLine($"ENC3 ISVALID: {flag}");
	}
}
